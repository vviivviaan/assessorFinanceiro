"""Parser determinístico de extratos em texto (PDF com texto ou lido por OCR)."""
import asyncio
import datetime

import pytest

from assessor_financeiro.core import file_import_service as fis
from assessor_financeiro.core.extrato_texto import parse_texto_extrato
from assessor_financeiro.state import AdvisorState

# Linhas fictícias no layout do "Extrato por período" da Caixa, com os
# defeitos típicos do OCR ("€" no lugar de "C", "|" e "—" soltos, valor colado no D).
TEXTO_OCR = """
Extrato por período
Período dos lançamentos 01/11/2026 até 30/11/2026
SALDO ANTERIOR R$ 100,00 C
Lançamentos Nr. Doc Histórico/Complemento Favorecido CPF/CNPJ Valor Saldo
30/11/2026 - 00:00:00 000000 SALDO DIA 0,00 €C 410,00 C
30/11/2026 - 14:12:19 301412 PIX RECEBIDO DADOS CONTA Uber do Brasil Tec **123.456/0*** 330,00 C 410,00 €
27/11/2026 - 16:49:59 271649 | DEB PIX QR COD DIN Posto Alfa Ltda **111.222/0*** 60,00 D 80,00 C
27/11/2026 - 09:55:40 270955 — DEB PIX QR COD DIN Oficina Mecanica Beta **333.444/0*%* 1.230,00D 140,00 €
26/11/2026 - 16:52:35] 261652 — CRED PIX CHAVE Loja Gama **555.666/0** 40,98 € 1.370,00 C
26/11/2026 - 12:33:19 261233 DEB PIX QR COD EST Maria Exemplo *+% 777.888*+* 10,00 D 1.329,02 C
23/11/2026 - 16:59:05 231659 CRED PIX CHAVE Loja Gama **555.666/0** 3840 1.339,02 C
19/11/2026 - 02:48:17 000000 CREDITO JUROS 0,05€ 1.300,62 C
Alô CAIXA: 4004 0104
"""


def test_le_lancamentos_e_ignora_saldos():
    r = parse_texto_extrato(TEXTO_OCR)
    assert [(t["type"], t["amount"]) for t in r.transacoes] == [
        ("Credito", 330.00),
        ("Debito", 60.00),
        ("Debito", 1230.00),
        ("Credito", 40.98),
        ("Debito", 10.00),
        ("Credito", 0.05),
    ]
    assert r.transacoes[0]["created_at"] == datetime.datetime(2026, 11, 30)
    assert r.reconhecido


def test_linha_com_valor_ilegivel_vira_duvidosa_e_nao_usa_o_saldo():
    r = parse_texto_extrato(TEXTO_OCR)
    assert r.linhas_duvidosas == 1  # "3840" sem vírgula
    assert 1339.02 not in [t["amount"] for t in r.transacoes]


def test_categoria_por_regra_ou_nome_do_favorecido():
    categorias = [t["category"] for t in parse_texto_extrato(TEXTO_OCR).transacoes]
    assert categorias[0] == "Transporte"  # Uber
    assert categorias[2] == "Manutenção/Veículo"  # oficina
    assert categorias[3] == "Loja Gama"
    assert categorias[4] == "Maria Exemplo"


def test_texto_sem_padrao_nao_e_reconhecido():
    assert not parse_texto_extrato("Fatura do cartão\nTotal R$ 300,00\n").reconhecido
    assert not parse_texto_extrato("").reconhecido


def test_tipo_pelo_historico_quando_falta_c_ou_d():
    texto = "\n".join(
        f"0{d}/11/2026 DEB PIX CHAVE Fulano {d}0,00 1.000,00" for d in range(1, 4)
    )
    r = parse_texto_extrato(texto)
    assert [t["type"] for t in r.transacoes] == ["Debito"] * 3


@pytest.mark.usefixtures("banco")
def test_pdf_de_extrato_no_padrao_nao_precisa_de_chave_de_api(monkeypatch):
    for nome in ("GROQ_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(nome, raising=False)
    import assessor_financeiro.state as state_mod

    monkeypatch.setattr(state_mod, "extrair_texto_pdf_detalhado", lambda raw: (TEXTO_OCR, True))
    estado = AdvisorState(_reflex_internal_init=True)
    transacoes, aviso = asyncio.run(estado._transacoes_do_pdf(b"%PDF", fis.ORIGEM_EXTRATO))
    assert len(transacoes) == 6
    assert "OCR" in aviso and "1 linha(s)" in aviso


@pytest.mark.usefixtures("banco")
def test_pdf_fora_do_padrao_sem_chave_pede_chave(monkeypatch):
    for nome in ("GROQ_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(nome, raising=False)
    import assessor_financeiro.state as state_mod

    monkeypatch.setattr(
        state_mod, "extrair_texto_pdf_detalhado", lambda raw: ("Fatura qualquer sem lançamentos", False)
    )
    estado = AdvisorState(_reflex_internal_init=True)
    with pytest.raises(fis.ErroImportacao, match="chave de API"):
        asyncio.run(estado._transacoes_do_pdf(b"%PDF", fis.ORIGEM_EXTRATO))


def test_layout_sem_coluna_de_saldo_aceita_um_valor_por_linha():
    texto = "\n".join([
        "01/11/2026 COMPRA SUPERMERCADO ALFA 120,50 D",
        "02/11/2026 SALARIO EMPRESA BETA 3.000,00 C",
        "03/11/2026 PIX ENVIADO JOAO 45,00 D",
    ])
    r = parse_texto_extrato(texto)
    assert [(t["type"], t["amount"]) for t in r.transacoes] == [
        ("Debito", 120.50), ("Credito", 3000.00), ("Debito", 45.00)
    ]
