"""Leitura da planilha de planejamento financeiro mensal (grade categoria x dia).

Formato (ex.: "F03 - Planejamento Financeiro - Template.xlsx"):
- uma aba por mês, com o mês no nome ("Julho2026", "Agosto 2026", "Set-2026"...);
- seções com um cabeçalho "Dia 01 ... Dia 31" (área REALIZADO);
- cada linha abaixo do cabeçalho é uma categoria e cada célula preenchida num
  dia é um lançamento daquele dia.

Leitura simplificada, só ENTRADAS e SAÍDAS:
- seções de entradas/receitas viram Crédito; todas as outras (despesas,
  dívidas) viram Débito;
- valor negativo inverte o sentido (ex.: -500 numa linha de entrada = saída);
- Previsto/Orçado, subtotais, totais e saldos são ignorados;
- se o "Total / Mês" de uma linha foi DIGITADO (não é fórmula) e passa da soma
  dos dias, a diferença entra como lançamento no dia 1º, para o total do app
  bater com o da planilha.

As seções são achadas pelos cabeçalhos "Dia 01", não por número de linha, para
continuar funcionando quando a pessoa insere ou apaga linhas.
"""
import calendar
import datetime
import io
import re
import unicodedata
from dataclasses import dataclass, field

_MESES = {
    "janeiro": 1, "jan": 1, "fevereiro": 2, "fev": 2, "marco": 3, "mar": 3,
    "abril": 4, "abr": 4, "maio": 5, "mai": 5, "junho": 6, "jun": 6,
    "julho": 7, "jul": 7, "agosto": 8, "ago": 8, "setembro": 9, "set": 9,
    "outubro": 10, "out": 10, "novembro": 11, "nov": 11, "dezembro": 12, "dez": 12,
}
_DIA = re.compile(r"^\s*dia\s*0?(\d{1,2})\s*$", re.IGNORECASE)
_LINHAS_IGNORADAS = ("total", "saldo", "previsto", "orcado", "realizado")
_LINHAS_DE_BUSCA_DO_CABECALHO = 60


@dataclass
class ResultadoPlanilha:
    transacoes: list[dict] = field(default_factory=list)
    meses: list[str] = field(default_factory=list)          # abas lidas
    abas_ignoradas: list[str] = field(default_factory=list)  # sem mês no nome

    @property
    def total_entradas(self) -> float:
        return sum(t["amount"] for t in self.transacoes if t["type"] == "Credito")

    @property
    def total_saidas(self) -> float:
        return sum(t["amount"] for t in self.transacoes if t["type"] == "Debito")


def _normalizar(texto) -> str:
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in texto if not unicodedata.combining(c)).lower().strip()


def mes_da_aba(nome: str) -> tuple[int, int] | None:
    """'Julho2026' -> (2026, 7). Aceita 'Julho 2026', 'jul-2026', '2026-07' etc."""
    nome_norm = _normalizar(nome)
    ano = re.search(r"(20\d{2})", nome_norm)
    if not ano:
        return None
    resto = nome_norm.replace(ano.group(1), " ")
    numero = re.search(r"\b(0?[1-9]|1[0-2])\b", resto)
    for palavra in re.findall(r"[a-z]+", resto):
        if palavra in _MESES:
            return int(ano.group(1)), _MESES[palavra]
    if numero:
        return int(ano.group(1)), int(numero.group(1))
    return None


def _colunas_dos_dias(linha) -> dict[int, int]:
    """{índice da coluna: dia} para uma linha de cabeçalho 'Dia 01 ... Dia 31'."""
    dias = {}
    for celula in linha:
        if isinstance(celula.value, str):
            achado = _DIA.match(celula.value)
            if achado and 1 <= int(achado.group(1)) <= 31:
                dias[celula.column] = int(achado.group(1))
    return dias


def _coluna_do_total(linha) -> int | None:
    for celula in linha:
        if isinstance(celula.value, str) and _normalizar(celula.value).startswith("total"):
            return celula.column
    return None


def eh_planilha_de_planejamento(raw_bytes: bytes) -> bool:
    """Tem alguma aba com o cabeçalho 'Dia 01 ... Dia 31'?"""
    try:
        from openpyxl import load_workbook

        livro = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    except Exception:
        return False
    try:
        for aba in livro.worksheets:
            for linha in aba.iter_rows(max_row=_LINHAS_DE_BUSCA_DO_CABECALHO):
                if len(_colunas_dos_dias(linha)) >= 28:
                    return True
        return False
    finally:
        livro.close()


def _tipo_da_secao(titulo: str) -> str:
    titulo = _normalizar(titulo)
    return "Credito" if ("entrada" in titulo or "receita" in titulo) else "Debito"


def _nome_da_secao(titulo: str) -> str:
    titulo = re.sub(r"^\s*gastos?\s+com\s+", "", str(titulo or "").strip(), flags=re.IGNORECASE)
    return titulo.strip() or "Outros"


def _nome_da_categoria(rotulo, secao: str) -> str:
    texto = str(rotulo or "").strip().strip('"“”').strip()
    return texto or _nome_da_secao(secao)


def _numero(valor) -> float | None:
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    if isinstance(valor, str):
        texto = valor.strip().replace("R$", "").replace(" ", "")
        if re.fullmatch(r"-?\d{1,3}(\.\d{3})*(,\d+)?|-?\d+(,\d+)?", texto):
            return float(texto.replace(".", "").replace(",", "."))
    return None


def ler_planilha_planejamento(raw_bytes: bytes) -> ResultadoPlanilha:
    from openpyxl import load_workbook

    # data_only=True: lê o último valor calculado das células (se o dia tiver uma
    # conta como "=20+30", vale o resultado).
    livro = load_workbook(io.BytesIO(raw_bytes), data_only=True)
    # Segunda leitura, com as fórmulas, só para saber se um total foi digitado.
    livro_formulas = load_workbook(io.BytesIO(raw_bytes), data_only=False)
    resultado = ResultadoPlanilha()
    for aba in livro.worksheets:
        aba_formulas = livro_formulas[aba.title]
        mes = mes_da_aba(aba.title)
        if mes is None:
            resultado.abas_ignoradas.append(aba.title)
            continue
        ano, numero_mes = mes
        ultimo_dia = calendar.monthrange(ano, numero_mes)[1]

        secao, tipo, colunas, coluna_total = None, None, {}, None
        leu_algo = False
        for linha in aba.iter_rows():
            dias = _colunas_dos_dias(linha)
            if len(dias) >= 28:  # começo de uma seção
                colunas = dias
                coluna_total = _coluna_do_total(linha)
                secao = linha[0].value
                tipo = _tipo_da_secao(secao)
                continue
            if not colunas:
                continue
            rotulo = linha[0].value
            if any(p in _normalizar(rotulo) for p in _LINHAS_IGNORADAS):
                # "Sub-Total", "Total das Saídas"... e o que vem depois de um
                # total só volta a contar no próximo cabeçalho "Dia 01".
                if "total" in _normalizar(rotulo) and "sub" not in _normalizar(rotulo):
                    colunas = {}
                continue
            categoria = _nome_da_categoria(rotulo, secao)
            soma_dias = 0.0
            for celula in linha:
                dia = colunas.get(celula.column)
                if dia is None or dia > ultimo_dia:
                    continue
                valor = _numero(celula.value)
                if not valor:
                    continue
                soma_dias += valor
                resultado.transacoes.append(_lancamento(categoria, valor, tipo, ano, numero_mes, dia))
                leu_algo = True
            if coluna_total:
                digitado = aba_formulas.cell(linha[0].row, coluna_total).value
                if isinstance(digitado, (int, float)) and not isinstance(digitado, bool):
                    diferenca = round(float(digitado) - soma_dias, 2)
                    if abs(diferenca) >= 0.01:
                        resultado.transacoes.append(
                            _lancamento(categoria, diferenca, tipo, ano, numero_mes, 1)
                        )
                        leu_algo = True
        if leu_algo:
            resultado.meses.append(aba.title)
    livro.close()
    livro_formulas.close()
    return resultado


def _lancamento(categoria: str, valor: float, tipo: str, ano: int, mes: int, dia: int) -> dict:
    """Valor negativo inverte o sentido (ex.: -500 numa linha de entrada = saída)."""
    tipo_final = tipo if valor > 0 else ("Debito" if tipo == "Credito" else "Credito")
    return {
        "category": categoria,
        "amount": round(abs(valor), 2),
        "type": tipo_final,
        "created_at": datetime.datetime(ano, mes, dia),
    }
