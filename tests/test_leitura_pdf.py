"""Leitura de extratos em PDF: leitor principal (pypdf), reserva (pdfium),
PDFs com senha e PDFs escaneados."""
import io

import pytest

pytest.importorskip("reportlab")
from pypdf import PdfReader, PdfWriter  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from assessor_financeiro.core import file_import_service as fis  # noqa: E402

LINHAS = [
    "EXTRATO DE CONTA CORRENTE - NOVEMBRO/2026",
    "03/11/2026  PIX RECEBIDO SALARIO            3.200,00 C",
    "05/11/2026  COMPRA CARTAO SUPERMERCADO        286,45 D",
    "10/11/2026  PAGAMENTO CONTA DE LUZ            154,90 D",
]


def pdf_com_texto() -> bytes:
    buffer = io.BytesIO()
    folha = canvas.Canvas(buffer)
    for i, linha in enumerate(LINHAS):
        folha.drawString(40, 780 - i * 18, linha)
    folha.showPage()
    folha.save()
    return buffer.getvalue()


def pdf_sem_texto() -> bytes:
    buffer = io.BytesIO()
    folha = canvas.Canvas(buffer)
    folha.rect(40, 600, 300, 150, fill=1)  # só desenho, nenhum texto (como um escaneado)
    folha.showPage()
    folha.save()
    return buffer.getvalue()


def criptografar(raw: bytes, senha: str) -> bytes:
    escritor = PdfWriter()
    for pagina in PdfReader(io.BytesIO(raw)).pages:
        escritor.add_page(pagina)
    escritor.encrypt(user_password=senha, owner_password="dono-123", algorithm="AES-128")
    saida = io.BytesIO()
    escritor.write(saida)
    return saida.getvalue()


def test_pdf_com_texto():
    texto = fis.extrair_texto_pdf(pdf_com_texto())
    assert "SUPERMERCADO" in texto and "3.200,00" in texto


def test_usa_o_leitor_reserva_quando_o_principal_nao_acha_texto(monkeypatch):
    monkeypatch.setattr(fis, "_texto_com_pypdf", lambda raw: "")
    texto = fis.extrair_texto_pdf(pdf_com_texto())
    assert "SUPERMERCADO" in texto and "PAGAMENTO CONTA DE LUZ" in texto


def test_usa_o_leitor_reserva_quando_o_principal_quebra(monkeypatch):
    def quebra(_raw):
        raise ValueError("fonte sem tabela de caracteres")

    monkeypatch.setattr(fis, "_texto_com_pypdf", quebra)
    assert "SALARIO" in fis.extrair_texto_pdf(pdf_com_texto())


def test_pdf_com_senha_vazia_abre_normalmente():
    texto = fis.extrair_texto_pdf(criptografar(pdf_com_texto(), ""))
    assert "SUPERMERCADO" in texto


def test_pdf_com_senha_de_verdade_avisa():
    with pytest.raises(fis.PdfProtegidoPorSenha):
        fis.extrair_texto_pdf(criptografar(pdf_com_texto(), "123456"))


def test_pdf_so_imagem_devolve_vazio():
    assert fis.extrair_texto_pdf(pdf_sem_texto()) == ""


def test_arquivo_que_nao_e_pdf_devolve_vazio():
    assert fis.extrair_texto_pdf(b"isso nao e um pdf") == ""
