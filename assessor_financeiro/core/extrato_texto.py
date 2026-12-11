"""Leitura determinística de extratos em texto (PDF de banco, inclusive via OCR).

Muitos extratos têm uma linha por lançamento no formato
    DATA [HORA] [DOC] HISTÓRICO [FAVORECIDO] [CPF/CNPJ] VALOR C|D  SALDO C|D
(ex.: "Extrato por período" da Caixa). Para esses, um parser por expressão
regular é mais confiável, rápido e barato que pedir para a IA interpretar o
texto inteiro: não depende de chave de API e não inventa valores.

Se o texto não seguir esse padrão (poucas linhas reconhecidas), quem chama deve
recorrer ao agente extrator (IA).
"""
import datetime
import re
from dataclasses import dataclass, field

from assessor_financeiro.core.categorizacao import categorizar

# Valor monetário brasileiro com indicador opcional de crédito/débito.
# O OCR costuma trocar o "C" por "€" ou juntar os dois ("€C", "C€").
_VALOR = re.compile(
    r"(?<![\d,.])(\d{1,3}(?:\.\d{3})*,\d{2})\s*(€C|C€|€|[CcDd])?(?![\w])"
)
_DATA_INICIAL = re.compile(r"^\s*(\d{2})/(\d{2})/(\d{4})")
_HORA = re.compile(r"^\s*-?\s*\d{2}:\d{2}(?::\d{2})?\]?")
_DOC = re.compile(r"^\s*[|—-]?\s*\d{4,}\b\s*[|—-]?")
# CPF/CNPJ mascarado, ex.: "**524.064/0***", "***.795.997**", "*+ 764.557"
_DOCUMENTO_MASCARADO = re.compile(r"[*+#%H]{1,}[\s.]*[\d.]*\d[\d./*+%#H-]*")

_LINHAS_DE_SALDO = ("SALDO", "SDO ", "S A L D O")

# Palavras que só descrevem o tipo de operação; tiradas para sobrar o nome do
# favorecido como categoria quando nenhuma regra de categoria se aplica.
_PALAVRAS_DE_OPERACAO = {
    "DEB", "DEBITO", "CRED", "CREDITO", "PIX", "QR", "COD", "DIN", "EST", "CHAVE",
    "RECEBIDO", "ENVIADO", "DADOS", "CONTA", "RECEBIMENTO", "TED", "DOC", "TEV",
    "TRANSF", "TRANSFERENCIA", "COMPRA", "CARTAO", "ELO", "VISA", "MASTER",
    "PAGAMENTO", "PAG", "PGTO", "BOLETO", "AUT", "ENVIO",
}

MIN_LANCAMENTOS = 3  # abaixo disso, o texto provavelmente não segue o padrão


@dataclass
class ResultadoExtrato:
    transacoes: list[dict] = field(default_factory=list)
    # Linhas com data que pareciam lançamento mas não puderam ser lidas com
    # segurança (ex.: OCR leu "3840" em vez de "38,40").
    linhas_duvidosas: int = 0

    @property
    def reconhecido(self) -> bool:
        return len(self.transacoes) >= MIN_LANCAMENTOS


def _valor(texto: str) -> float:
    return float(texto.replace(".", "").replace(",", "."))


def _tipo(indicador: str | None, descricao: str) -> str | None:
    if indicador:
        return "Debito" if indicador.upper() == "D" else "Credito"
    desc = descricao.upper()
    if re.search(r"\b(DEB|DEBITO|ENVIADO|COMPRA|PAGAMENTO|PAG|PGTO|SAQUE|TARIFA)\b", desc):
        return "Debito"
    if re.search(r"\b(CRED|CREDITO|RECEBIDO|RECEBIMENTO|DEPOSITO|SALARIO|ESTORNO)\b", desc):
        return "Credito"
    return None


def _limpar_descricao(trecho: str) -> str:
    trecho = _HORA.sub("", trecho, count=1)
    trecho = _DOC.sub("", trecho, count=1)
    trecho = _DOCUMENTO_MASCARADO.sub(" ", trecho)
    trecho = re.sub(r"[|—_]+", " ", trecho)
    return " ".join(trecho.split()).strip(" -.,+*%#")


def _nome_do_favorecido(descricao: str) -> str:
    palavras = [p for p in descricao.split() if p.upper().strip(".,") not in _PALAVRAS_DE_OPERACAO]
    return " ".join(palavras).strip() or descricao


def _categoria(descricao: str) -> str:
    categoria = categorizar(descricao)
    if categoria:
        return categoria
    return _nome_do_favorecido(descricao).title() or "Sem descrição"


def parse_texto_extrato(texto: str) -> ResultadoExtrato:
    """Transforma o texto de um extrato em transações. Ignora linhas de saldo,
    valores zerados e qualquer linha sem data no começo."""
    candidatas = []  # (data, resto da linha, valores encontrados)
    for linha in (texto or "").splitlines():
        data_achada = _DATA_INICIAL.match(linha)
        if not data_achada:
            continue
        dia, mes, ano = (int(x) for x in data_achada.groups())
        try:
            data = datetime.datetime(ano, mes, dia)
        except ValueError:
            continue
        resto = linha[data_achada.end():]
        if any(marca in resto.upper() for marca in _LINHAS_DE_SALDO):
            continue
        candidatas.append((data, resto, list(_VALOR.finditer(resto))))

    # Se a maioria das linhas traz "valor + saldo", uma linha com um número só
    # quase sempre é um valor que o OCR leu errado (ex.: "3840" em vez de
    # "38,40"): o único número legível ali é o SALDO, que não pode virar lançamento.
    com_saldo = sum(1 for _, _, valores in candidatas if len(valores) >= 2)
    layout_com_saldo = com_saldo > len(candidatas) / 2

    resultado = ResultadoExtrato()
    for data, resto, valores in candidatas:
        if len(valores) >= 2:
            lancamento = valores[-2]  # o último é o saldo após o lançamento
        elif len(valores) == 1 and valores[0].group(2) and not layout_com_saldo:
            lancamento = valores[0]
        else:
            resultado.linhas_duvidosas += 1
            continue

        valor = _valor(lancamento.group(1))
        if valor == 0:
            continue
        descricao = _limpar_descricao(resto[: lancamento.start()])
        tipo = _tipo(lancamento.group(2), descricao)
        if tipo is None or not descricao:
            resultado.linhas_duvidosas += 1
            continue
        resultado.transacoes.append(
            {
                "category": _categoria(descricao),
                "amount": valor,
                "type": tipo,
                "created_at": data,
            }
        )
    return resultado
