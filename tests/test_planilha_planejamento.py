"""Planilha de planejamento mensal (grade categoria x dia), lida só como
entradas e saídas."""
import asyncio
import datetime
import io

import pytest
from openpyxl import Workbook

from assessor_financeiro.core import file_import_service as fis
from assessor_financeiro.core.planilha_planejamento import (
    eh_planilha_de_planejamento,
    ler_planilha_planejamento,
    mes_da_aba,
)
from assessor_financeiro.state import AdvisorState

DIAS = [f"Dia {d:02d}" for d in range(1, 32)]  # colunas G (7) a AK (37)


def _cabecalho(aba, linha, titulo):
    aba.cell(linha, 1, titulo)
    aba.cell(linha, 2, "Mensal")
    aba.cell(linha, 4, "Total / Mês")
    for i, rotulo in enumerate(DIAS):
        aba.cell(linha, 7 + i, rotulo)


def _dia(aba, linha, dia, valor):
    aba.cell(linha, 6 + dia, valor)


def planilha(abas=("Julho2026",)) -> bytes:
    livro = Workbook()
    livro.remove(livro.active)
    for nome in abas:
        aba = livro.create_sheet(nome)
        aba["A2"] = "PLANEJAMENTO FINANCEIRO — ACOMPANHAMENTO MENSAL"
        aba["A5"], aba["B5"] = "Total das Entradas Líquidas", "=B26"
        _cabecalho(aba, 12, "Entradas (Receitas)")
        aba["A13"], aba["B13"] = "Salário", 3000
        _dia(aba, 13, 5, 3000)
        _dia(aba, 13, 6, -200)  # negativo numa entrada = saída
        aba["A14"] = "Freela"
        aba["D14"] = "=SUM(G14:AK14)"
        _dia(aba, 14, 20, "1.500,50")  # número digitado como texto
        aba["A15"], aba["G15"] = "Sub-Total", "=SUM(G13:G14)"
        _cabecalho(aba, 34, "Gastos com Moradia ")
        aba["A35"] = "Aluguel"
        _dia(aba, 35, 10, 1200)
        _dia(aba, 36, 2, 15)  # linha sem nome -> categoria da seção
        aba["A37"], aba["G37"] = "Sub-Total", "=SUM(G35:G36)"
        aba["A50"], aba["D50"] = "Total das Saídas", "=SUM(D35:D36)"
        _dia(aba, 51, 3, 999)  # depois de um total e antes de outro cabeçalho: ignorado
        _cabecalho(aba, 60, "Dívidas - Empréstimos")
        aba["A61"], aba["D61"] = "Cartão", 300  # total digitado, sem valores por dia
        aba["A62"], aba["D62"] = "Empréstimo", "=SUM(G62:AK62)"
        _dia(aba, 62, 31, 80)
        aba["A70"], aba["D70"] = "Saldo Final do Período", "=D26-D50"
    saida = io.BytesIO()
    livro.save(saida)
    return saida.getvalue()


def test_reconhece_o_formato():
    assert eh_planilha_de_planejamento(planilha())
    livro = Workbook()
    livro.active.append(["data", "descricao", "valor"])
    saida = io.BytesIO()
    livro.save(saida)
    assert not eh_planilha_de_planejamento(saida.getvalue())
    assert not eh_planilha_de_planejamento(b"nao e planilha")


@pytest.mark.parametrize(
    "nome, esperado",
    [("Julho2026", (2026, 7)), ("Março 2027", (2027, 3)), ("set-2026", (2026, 9)),
     ("2026-11", (2026, 11)), ("Resumo", None)],
)
def test_mes_pelo_nome_da_aba(nome, esperado):
    assert mes_da_aba(nome) == esperado


def test_le_entradas_e_saidas():
    r = ler_planilha_planejamento(planilha())
    lancamentos = sorted(
        (t["created_at"].day, t["type"], t["amount"], t["category"]) for t in r.transacoes
    )
    assert lancamentos == [
        (1, "Debito", 300.0, "Cartão"),  # total digitado sem dias -> dia 1º
        (2, "Debito", 15.0, "Moradia"),
        (5, "Credito", 3000.0, "Salário"),
        (6, "Debito", 200.0, "Salário"),
        (10, "Debito", 1200.0, "Aluguel"),
        (20, "Credito", 1500.5, "Freela"),
        (31, "Debito", 80.0, "Empréstimo"),
    ]
    assert r.transacoes[0]["created_at"] == datetime.datetime(2026, 7, 5)
    assert r.total_entradas == 4500.5 and r.total_saidas == 1795.0
    assert r.meses == ["Julho2026"]


def test_dia_que_nao_existe_no_mes_e_ignorado():
    r = ler_planilha_planejamento(planilha(("Setembro2026",)))  # setembro tem 30 dias
    assert all(t["created_at"].day <= 30 for t in r.transacoes)
    assert "Empréstimo" not in [t["category"] for t in r.transacoes]


def test_aba_sem_mes_fica_de_fora():
    r = ler_planilha_planejamento(planilha(("Julho2026", "Resumo")))
    assert r.meses == ["Julho2026"] and r.abas_ignoradas == ["Resumo"]


@pytest.mark.usefixtures("banco")
def test_importar_duas_vezes_nao_duplica():
    from assessor_financeiro.core import auth_service as auth

    estado = AdvisorState(_reflex_internal_init=True)
    estado._definir_usuario(auth.registrar("a@b.com", "senha-forte-1"))
    estado.session_id_ativo = f"usuario_{estado.usuario_id}"

    novas, aviso = asyncio.run(estado._transacoes_da_planilha_planejamento(planilha()))
    assert len(novas) == 7 and "Julho2026" in aviso and "R$ 4.500,50" in aviso
    estado._add_transactions(novas)

    with pytest.raises(fis.ErroImportacao, match="já estavam registrados"):
        asyncio.run(estado._transacoes_da_planilha_planejamento(planilha()))

    novas, aviso = asyncio.run(
        estado._transacoes_da_planilha_planejamento(planilha(("Julho2026", "Agosto2026")))
    )
    assert len(novas) == 7 and "7 lançamento(s) já estavam registrados" in aviso
