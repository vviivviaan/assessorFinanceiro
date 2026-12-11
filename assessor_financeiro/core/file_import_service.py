"""Serviço de importação de extratos financeiros em múltiplos formatos.

Isola as bibliotecas de parsing (pandas, ofxparse, pypdf) num único lugar do
sistema. Cada formato tabular (CSV, XLSX, OFX) converge para o mesmo shape de
colunas (`COLUNAS_PADRAO`), então o restante do app (`state.py`) não precisa
saber qual formato foi enviado — só itera o DataFrame resultante.

PDF é tratado à parte: extratos em PDF não têm uma tabela fixa (cada banco
formata diferente), então aqui só extraímos o texto bruto; quem transforma
esse texto em transações estruturadas é o agente extrator (LLM), orquestrado
em `state.py` — a mesma infraestrutura que já processa o texto do chat.
"""
import io
import logging
from pathlib import Path

import pandas as pd

COLUNAS_PADRAO = ["data", "descricao", "valor", "tipo"]
_INDICE_COLUNA_VALOR = COLUNAS_PADRAO.index("valor")

ORIGEM_EXTRATO = "extrato"
ORIGEM_FATURA = "fatura"

_CREDITO = {"credito", "crédito"}
_DEBITO = {"debito", "débito"}
# Linhas de fatura de cartão que NÃO são gasto novo: o pagamento da fatura já
# aparece como débito no extrato da conta, então contá-lo de novo duplicaria.
_PALAVRAS_PAGAMENTO_FATURA = ("pagamento", "pgto", "pag fatura", "pagto", "saldo anterior")


class ErroImportacao(ValueError):
    """Problema no conteúdo do arquivo; a mensagem já é amigável pra mostrar no chat."""


FORMATOS_TABULARES_SUPORTADOS = {".csv", ".xlsx", ".xls", ".ofx", ".qfx"}
FORMATOS_SUPORTADOS = FORMATOS_TABULARES_SUPORTADOS | {".pdf"}


def _numero(bruto) -> float:
    """Converte "43.13", "43,13", "1.234,50" ou "R$ 1.234,50" em float (ValueError se não der)."""
    texto = str(bruto).replace("R$", "").strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    return float(texto)


def _primeira_linha_e_cabecalho(primeira_linha: list) -> bool:
    """Detecta se a primeira linha é um cabeçalho (ex.: "data,descricao,valor,tipo").

    O arquivo não tem um cabeçalho fixo esperado, mas é comum que exportações
    reais venham com um — em vez de exigir que o usuário sempre remova a
    primeira linha, checamos se a coluna que deveria ser numérica (`valor`)
    de fato converte para número. Se não converter, é texto de cabeçalho, e a
    linha é descartada.
    """
    try:
        _numero(primeira_linha[_INDICE_COLUNA_VALOR])
        return False
    except (ValueError, IndexError):
        return True


def _tentar_numero(valor):
    """Converte para número quando dá; senão devolve como veio (a validação
    em `normalizar_transacoes` aponta a linha problemática com uma mensagem clara)."""
    try:
        return _numero(valor)
    except ValueError:
        return valor


def _padronizar_colunas(bruto: pd.DataFrame) -> pd.DataFrame:
    """Leva uma tabela lida SEM cabeçalho para as colunas padrão.

    Aceita 3 colunas (data, descrição, valor — a coluna `tipo` é opcional e,
    se faltar, será deduzida pelo sinal do valor) ou 4 (com `tipo`), com ou
    sem linha de cabeçalho (detectada automaticamente).
    """
    if bruto.shape[1] < 3:
        raise ErroImportacao(
            "O arquivo precisa ter pelo menos 3 colunas: data, descrição e valor "
            "(a coluna tipo é opcional)."
        )
    bruto = bruto.copy()
    if bruto.shape[1] == 3:
        bruto["tipo"] = ""
    bruto = bruto.iloc[:, : len(COLUNAS_PADRAO)]
    bruto.columns = COLUNAS_PADRAO
    if bruto.empty:
        return bruto

    if _primeira_linha_e_cabecalho(bruto.iloc[0].tolist()):
        bruto = bruto.iloc[1:]

    bruto["descricao"] = bruto["descricao"].astype(str).str.strip()
    bruto["tipo"] = (
        bruto["tipo"].fillna("").astype(str).str.strip().replace({"nan": "", "None": ""})
    )
    bruto["valor"] = bruto["valor"].map(_tentar_numero)
    return bruto.reset_index(drop=True)


def _decodificar_csv(raw_bytes: bytes) -> str:
    """Texto do CSV: UTF-8 (com ou sem BOM) e, se não for, Latin-1/Windows-1252,
    que é como muitos bancos e o Excel no Windows exportam."""
    for codificacao in ("utf-8-sig", "cp1252"):
        try:
            return raw_bytes.decode(codificacao)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("latin-1")


def _detectar_separador(texto: str) -> str:
    """Separador de colunas: vírgula (padrão), ponto e vírgula (Excel/bancos
    brasileiros, onde a vírgula é o separador decimal) ou tabulação."""
    primeira_linha = next((linha for linha in texto.splitlines() if linha.strip()), "")
    for separador in (";", "\t"):
        if primeira_linha.count(separador) >= 2:
            return separador
    return ","


def parse_transacoes_csv(raw_bytes: bytes) -> pd.DataFrame:
    """Lê os bytes de um CSV de extrato/fatura e retorna um DataFrame limpo.

    Colunas na ordem: data, descricao, valor e (opcional) tipo. Funciona com
    ou sem linha de cabeçalho (detectada automaticamente), separado por
    vírgula, ponto e vírgula ou tabulação, em UTF-8 ou Latin-1.
    """
    texto = _decodificar_csv(raw_bytes)
    try:
        bruto = pd.read_csv(
            io.StringIO(texto),
            header=None,
            dtype=str,
            keep_default_na=False,
            sep=_detectar_separador(texto),
        )
    except pd.errors.EmptyDataError:
        raise ErroImportacao("O arquivo está vazio.") from None
    except pd.errors.ParserError:
        raise ErroImportacao(
            "Não consegui ler o CSV: as linhas não têm todas o mesmo número de "
            "colunas. Confira se é data, descrição, valor e (opcional) tipo."
        ) from None
    return _padronizar_colunas(bruto)


def parse_transacoes_xlsx(raw_bytes: bytes) -> pd.DataFrame:
    """Lê uma planilha Excel (.xlsx/.xls) com o mesmo layout do CSV (com ou sem cabeçalho)."""
    bruto = pd.read_excel(io.BytesIO(raw_bytes), header=None)
    return _padronizar_colunas(bruto)


def parse_transacoes_ofx(raw_bytes: bytes) -> pd.DataFrame:
    """Lê um extrato bancário no formato OFX/QFX (padrão de exportação de bancos).

    O tipo (Crédito/Débito) é derivado do sinal do valor, não do campo
    `trntype` do OFX — esse campo tem valores variados demais entre bancos
    (CREDIT, DEBIT, PAYMENT, POS, ATM, ...) para mapear com confiança, mas o
    sinal do valor é universal no padrão OFX.
    """
    from ofxparse import OfxParser

    ofx = OfxParser.parse(io.BytesIO(raw_bytes))

    linhas = []
    for conta in ofx.accounts:
        if conta.statement is None:
            continue
        for transacao in conta.statement.transactions:
            valor = float(transacao.amount)
            descricao = (transacao.memo or transacao.payee or "Transação OFX").strip()
            linhas.append({
                "data": transacao.date,
                "descricao": descricao,
                "valor": abs(valor),
                "tipo": "Credito" if valor >= 0 else "Debito",
            })

    return pd.DataFrame(linhas, columns=COLUNAS_PADRAO)


def normalizar_transacoes(df: pd.DataFrame, origem: str = ORIGEM_EXTRATO) -> tuple[pd.DataFrame, int]:
    """Valida e completa as colunas `valor` e `tipo` de um arquivo importado.

    - `valor` precisa ser numérico (aceita vírgula decimal e "R$").
    - `tipo` preenchido precisa ser crédito ou débito; qualquer outra coisa
      (ex.: uma categoria como "supermercado") é rejeitada com a linha do
      problema — antes o gasto entrava no banco e sumia dos totais.
    - `tipo` vazio é deduzido do sinal do valor. Extrato: positivo = crédito
      (entrada), negativo = débito. Fatura de cartão: o contrário (compra
      vem positiva = débito; estorno vem negativo = crédito).
    - Fatura: linhas de pagamento da fatura são descartadas (já contam no
      extrato da conta). Devolve também quantas foram descartadas.
    """
    df = df.copy()
    ignoradas = 0
    linhas = []
    for posicao, linha in enumerate(df.itertuples(index=False), start=1):
        numero_linha = posicao  # posição entre as linhas de dados (sem contar o cabeçalho)
        try:
            valor = _numero(linha.valor)
        except ValueError:
            raise ErroImportacao(
                f"Linha {numero_linha}: o valor '{linha.valor}' não é um número."
            ) from None

        descricao = str(linha.descricao).strip()
        if origem == ORIGEM_FATURA and any(
            p in descricao.lower() for p in _PALAVRAS_PAGAMENTO_FATURA
        ):
            ignoradas += 1
            continue

        tipo_bruto = str(linha.tipo).strip().lower()
        if tipo_bruto in _CREDITO:
            tipo = "Credito"
        elif tipo_bruto in _DEBITO:
            tipo = "Debito"
        elif tipo_bruto in ("", "nan", "none"):
            positivo = valor >= 0
            if origem == ORIGEM_FATURA:
                tipo = "Debito" if positivo else "Credito"
            else:
                tipo = "Credito" if positivo else "Debito"
        else:
            raise ErroImportacao(
                f"Linha {numero_linha}: a coluna de tipo tem '{linha.tipo}', mas só "
                "são aceitos 'Credito' ou 'Debito' (ou deixe vazio que eu deduzo "
                "pelo sinal do valor). Confira se a ordem das colunas é "
                "data, descrição, valor, tipo."
            )
        linhas.append({"data": linha.data, "descricao": descricao, "valor": abs(valor), "tipo": tipo})

    return pd.DataFrame(linhas, columns=COLUNAS_PADRAO), ignoradas


def parse_extrato_tabular(
    nome_arquivo: str, raw_bytes: bytes, origem: str = ORIGEM_EXTRATO
) -> pd.DataFrame:
    """Detecta o formato tabular pela extensão e devolve um DataFrame padronizado e validado.

    Não cobre PDF — para isso, use `extrair_texto_pdf` (o texto ainda precisa
    passar pelo agente extrator, que não é responsabilidade deste módulo).
    `origem` ("extrato" ou "fatura") define como o tipo é deduzido quando
    vem vazio. Use `parse_extrato_com_resumo` pra saber também quantas linhas
    de pagamento de fatura foram descartadas.
    """
    return parse_extrato_com_resumo(nome_arquivo, raw_bytes, origem)[0]


def parse_extrato_com_resumo(
    nome_arquivo: str, raw_bytes: bytes, origem: str = ORIGEM_EXTRATO
) -> tuple[pd.DataFrame, int]:
    extensao = Path(nome_arquivo).suffix.lower()

    if extensao == ".csv":
        df = parse_transacoes_csv(raw_bytes)
    elif extensao in (".xlsx", ".xls"):
        df = parse_transacoes_xlsx(raw_bytes)
    elif extensao in (".ofx", ".qfx"):
        # OFX já traz o tipo pelo sinal; só passa pela validação (e pelo filtro de pagamentos).
        df = parse_transacoes_ofx(raw_bytes)
    else:
        msg = f"Formato de arquivo não suportado para importação tabular: '{extensao}'"
        raise ValueError(msg)

    return normalizar_transacoes(df, origem)


MIN_CARACTERES_TEXTO_PDF = 20  # menos que isso = nada útil extraído


class PdfProtegidoPorSenha(ValueError):
    """O PDF exige senha para abrir (comum em faturas de cartão)."""


def _texto_util(texto: str) -> bool:
    return len("".join(texto.split())) >= MIN_CARACTERES_TEXTO_PDF


def _texto_com_pypdf(raw_bytes: bytes) -> str:
    from pypdf import PdfReader

    leitor = PdfReader(io.BytesIO(raw_bytes))
    if leitor.is_encrypted:
        # Muitos bancos "protegem" o PDF com senha de usuário vazia: abre sem pedir nada.
        try:
            if not leitor.decrypt(""):
                raise PdfProtegidoPorSenha()
        except PdfProtegidoPorSenha:
            raise
        except Exception as erro:  # algoritmo de criptografia não suportado etc.
            raise PdfProtegidoPorSenha() from erro
    paginas = []
    for pagina in leitor.pages:
        try:
            paginas.append(pagina.extract_text() or "")
        except Exception:  # uma página problemática não derruba as outras
            paginas.append("")
    return "\n".join(paginas).strip()


def _texto_com_pdfium(raw_bytes: bytes) -> str:
    """Leitor de reserva (motor de PDF do Chrome). Lê fontes e codificações que o
    pypdf às vezes não entende, caso comum em extratos de banco."""
    import pypdfium2 as pdfium

    try:
        documento = pdfium.PdfDocument(raw_bytes)
    except pdfium.PdfiumError as erro:
        if "password" in str(erro).lower():
            raise PdfProtegidoPorSenha() from erro
        raise
    try:
        paginas = []
        for indice in range(len(documento)):
            pagina = documento[indice]
            pagina_texto = pagina.get_textpage()
            paginas.append(pagina_texto.get_text_bounded() or "")
            pagina_texto.close()
            pagina.close()
        return "\n".join(paginas).replace("\r\n", "\n").replace("\r", "\n").strip()
    finally:
        documento.close()


# --- OCR (PDF que é só imagem) ---
OCR_DPI = 300           # abaixo disso o tesseract erra vírgulas e dígitos
OCR_MAX_PAGINAS = 10    # limita tempo e memória (plano gratuito: 512 MB)
# O Render gratuito tem só uma fração de CPU: uma página pode levar bem mais
# que no computador. Folga grande para não abortar no meio.
OCR_TIMEOUT_SEG = 240

logger = logging.getLogger(__name__)


def ocr_disponivel() -> bool:
    """O OCR usa o programa `tesseract` (instalado na imagem Docker). No Windows
    local ele normalmente não existe, e então o OCR fica desligado."""
    import shutil

    return shutil.which("tesseract") is not None


def _idioma_ocr() -> str:
    import subprocess

    try:
        saida = subprocess.run(
            ["tesseract", "--list-langs"], capture_output=True, text=True, timeout=15
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return "eng"
    idiomas = {linha.strip() for linha in saida.splitlines()}
    return "por" if "por" in idiomas else "eng"


def _imagem_da_pagina(documento, indice: int) -> bytes:
    """Imagem da página em tons de cinza, a OCR_DPI, no formato PGM (que o
    tesseract lê direto). Feito à mão para não depender do Pillow, que não está
    instalado na imagem Docker."""
    pagina = documento[indice]
    try:
        bitmap = pagina.render(scale=OCR_DPI / 72, grayscale=True)
        largura, altura, passo = bitmap.width, bitmap.height, bitmap.stride
        bruto = bytes(bitmap.buffer)
        if passo == largura:
            pixels = bruto[: largura * altura]
        else:  # cada linha pode ter bytes de preenchimento no fim
            pixels = b"".join(
                bruto[linha * passo: linha * passo + largura] for linha in range(altura)
            )
        return f"P5\n{largura} {altura}\n255\n".encode("ascii") + pixels
    finally:
        pagina.close()


def _texto_com_ocr(raw_bytes: bytes) -> str:
    """Renderiza cada página como imagem e passa pelo tesseract, uma por vez
    (pouca memória). Problemas ficam registrados no log do servidor."""
    import os
    import subprocess
    import time

    import pypdfium2 as pdfium

    idioma = _idioma_ocr()
    # Uma thread só: com CPU limitada (Render gratuito), várias threads do
    # OpenMP disputam a mesma fatia de CPU e o OCR fica muito mais lento.
    ambiente = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    documento = pdfium.PdfDocument(raw_bytes)
    try:
        total = min(len(documento), OCR_MAX_PAGINAS)
        paginas = []
        for indice in range(total):
            inicio = time.monotonic()
            png = _imagem_da_pagina(documento, indice)
            try:
                resultado = subprocess.run(
                    # psm 6 = bloco uniforme de texto: mantém cada lançamento numa linha
                    ["tesseract", "stdin", "stdout", "-l", idioma, "--psm", "6"],
                    input=png,
                    capture_output=True,
                    timeout=OCR_TIMEOUT_SEG,
                    env=ambiente,
                )
            except subprocess.TimeoutExpired:
                logger.warning("OCR: página %d/%d passou de %ss", indice + 1, total, OCR_TIMEOUT_SEG)
                print(f"[vivIA] OCR: página {indice + 1}/{total} demorou demais", flush=True)
                continue
            texto = resultado.stdout.decode("utf-8", errors="ignore")
            print(
                f"[vivIA] OCR: página {indice + 1}/{total} ({idioma}) em "
                f"{time.monotonic() - inicio:.1f}s, código {resultado.returncode}, "
                f"{len(texto)} caracteres",
                flush=True,
            )
            if resultado.returncode != 0:
                # Ex.: -9 = processo morto por falta de memória.
                erro = resultado.stderr.decode("utf-8", errors="ignore")[-500:]
                print(f"[vivIA] OCR: tesseract falhou: {erro}", flush=True)
            paginas.append(texto)
        return "\n".join(paginas).strip()
    finally:
        documento.close()


def extrair_texto_pdf_detalhado(raw_bytes: bytes) -> tuple[str, bool]:
    """Como `extrair_texto_pdf`, mas também diz se o texto veio de OCR (True),
    para o extrator saber que pode haver erros de leitura."""
    texto = extrair_texto_pdf(raw_bytes)
    if texto or not ocr_disponivel():
        return texto, False
    try:
        texto_ocr = _texto_com_ocr(raw_bytes)
    except Exception as erro:
        logger.exception("OCR falhou")
        print(f"[vivIA] OCR falhou: {type(erro).__name__}: {erro}", flush=True)
        return "", False
    return (texto_ocr, True) if _texto_util(texto_ocr) else ("", False)


def extrair_texto_pdf(raw_bytes: bytes) -> str:
    """Extrai todo o texto de um PDF (ex.: extrato bancário exportado em PDF).

    O texto extraído é passado adiante para o agente extrator (LLM) interpretar
    — PDFs de extrato não têm uma tabela fixa e variam demais entre bancos
    para um parser determinístico dar conta de todos.

    Tenta primeiro o pypdf e, se ele não achar texto útil (ou falhar), usa o
    pdfium como reserva. Devolve "" só quando nenhum dos dois acha texto, o que
    na prática indica PDF escaneado (imagem). Levanta `PdfProtegidoPorSenha`
    quando o arquivo exige senha.
    """
    texto = ""
    try:
        texto = _texto_com_pypdf(raw_bytes)
    except PdfProtegidoPorSenha:
        raise
    except Exception:
        texto = ""
    if _texto_util(texto):
        return texto
    try:
        reserva = _texto_com_pdfium(raw_bytes)
    except PdfProtegidoPorSenha:
        raise
    except Exception:
        reserva = ""
    return reserva if _texto_util(reserva) else ""
