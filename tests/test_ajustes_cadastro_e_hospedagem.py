"""Ajustes de dezembro: banco da hospedagem, nome no cadastro e saudação,
e-mail de confirmação (Brevo), aviso sem chave de API e ajuda dos provedores."""
import asyncio
import importlib
import json
from pathlib import Path

import pytest

from assessor_financeiro.core import auth_service as auth
from assessor_financeiro.core import email_service
from assessor_financeiro.core.auth_service import ErroAutenticacao
from assessor_financeiro.state import AdvisorState

RAIZ = Path(__file__).resolve().parent.parent


def estado_logado(usuario):
    estado = AdvisorState(_reflex_internal_init=True)
    estado._definir_usuario(usuario)
    return estado


def rodar(coro):
    return asyncio.run(coro)


class TestBancoDaHospedagem:
    @pytest.fixture
    def rxconfig(self):
        import rxconfig

        return importlib.reload(rxconfig)

    def test_database_url_tem_prioridade_sobre_db_url(self, rxconfig, monkeypatch):
        monkeypatch.setenv("DB_URL", "sqlite:////app/data/reflex.db")
        monkeypatch.setenv("DATABASE_URL", "postgresql://u:s@neon.tech/db?sslmode=require")
        assert rxconfig._url_do_banco() == "postgresql+psycopg2://u:s@neon.tech/db?sslmode=require"

    def test_sem_database_url_usa_db_url_e_depois_sqlite_local(self, rxconfig, monkeypatch):
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("DB_URL", "sqlite:////app/data/reflex.db")
        assert rxconfig._url_do_banco() == "sqlite:////app/data/reflex.db"
        monkeypatch.delenv("DB_URL")
        assert rxconfig._url_do_banco() == "sqlite:///reflex.db"

    def test_avisa_quando_roda_no_render_com_sqlite(self, rxconfig, monkeypatch, capsys):
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.delenv("DB_URL", raising=False)
        monkeypatch.setenv("RENDER", "true")
        rxconfig._url_do_banco()
        assert "perdidos a cada reinício" in capsys.readouterr().out

    def test_imagem_docker_nao_fixa_sqlite(self):
        dockerfile = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
        assert "ENV DB_URL" not in dockerfile

    def test_caddy_responde_healthz(self):
        assert "handle /healthz" in (RAIZ / "Caddyfile").read_text(encoding="utf-8")


@pytest.mark.usefixtures("banco")
class TestNomeNoCadastro:
    def test_registra_com_nome_normalizado(self):
        usuario = auth.registrar("a@b.com", "senha-forte-1", "  Vivian   Moreira  ")
        assert usuario.nome == "Vivian Moreira"

    def test_nome_obrigatorio_na_tela(self):
        with pytest.raises(ErroAutenticacao, match="nome completo"):
            auth.registrar("a@b.com", "senha-forte-1", " ")
        with pytest.raises(ErroAutenticacao, match="no máximo"):
            auth.registrar("a@b.com", "senha-forte-1", "x" * 200)

    def test_primeiro_nome(self):
        assert auth.primeiro_nome("  vivian moreira ") == "vivian"
        assert auth.primeiro_nome("") == ""

    def test_saudacao_com_e_sem_nome(self):
        com_nome = estado_logado(auth.registrar("a@b.com", "senha-forte-1", "Vivian Lacerda"))
        assert com_nome.saudacao == "Olá, Vivian!"
        sem_nome = estado_logado(auth.registrar("c@d.com", "senha-forte-1"))
        assert sem_nome.saudacao == "Olá!"

    def test_criar_conta_pela_tela_guarda_o_nome_e_envia_confirmacao(self, monkeypatch):
        enviados = []
        monkeypatch.setattr(
            auth, "enviar_confirmacao_cadastro_em_segundo_plano",
            lambda email, nome="": enviados.append((email, nome)),
        )
        estado = AdvisorState(_reflex_internal_init=True)
        estado.auth_modo = "criar"
        estado.auth_nome = "Ana Maria Souza"
        estado.auth_email = "Ana@Exemplo.com"
        estado.auth_senha = "senha-forte-1"
        estado.enviar_auth()
        assert estado.usuario_id > 0
        assert estado.usuario_nome == "Ana Maria Souza"
        assert estado.saudacao == "Olá, Ana!"
        assert enviados == [("ana@exemplo.com", "Ana Maria Souza")]

    def test_criar_conta_sem_nome_mostra_erro(self, monkeypatch):
        monkeypatch.setattr(auth, "enviar_confirmacao_cadastro_em_segundo_plano", lambda *a: None)
        estado = AdvisorState(_reflex_internal_init=True)
        estado.auth_modo = "criar"
        estado.auth_email = "ana@exemplo.com"
        estado.auth_senha = "senha-forte-1"
        estado.enviar_auth()
        assert estado.usuario_id == 0
        assert "nome completo" in estado.auth_erro

    def test_login_traz_o_nome(self):
        auth.registrar("a@b.com", "senha-forte-1", "Vivian Lacerda")
        estado = AdvisorState(_reflex_internal_init=True)
        estado.auth_email = "a@b.com"
        estado.auth_senha = "senha-forte-1"
        estado.enviar_auth()
        assert estado.usuario_nome == "Vivian Lacerda"

    def test_alterar_nome_nas_configuracoes(self):
        estado = estado_logado(auth.registrar("a@b.com", "senha-forte-1"))
        estado.abrir_config()
        estado.set_cfg_nome("Vivian Lacerda")
        rodar(estado.salvar_nome_conta())
        assert estado.cfg_nome_ok and estado.usuario_nome == "Vivian Lacerda"
        assert auth.repo.get_usuario(estado.usuario_id).nome == "Vivian Lacerda"
        estado.set_cfg_nome("x")
        rodar(estado.salvar_nome_conta())
        assert not estado.cfg_nome_ok and estado.usuario_nome == "Vivian Lacerda"


@pytest.mark.usefixtures("banco")
class TestConfirmacaoDeCadastro:
    def test_envia_com_o_primeiro_nome(self, monkeypatch):
        enviados = []
        monkeypatch.setattr(email_service, "configurado", lambda: True)
        monkeypatch.setattr(email_service, "enviar", lambda *a: enviados.append(a))
        assert auth.enviar_confirmacao_cadastro("a@b.com", "Vivian Lacerda") is True
        para, assunto, texto = enviados[0]
        assert para == "a@b.com" and "conta criada" in assunto
        assert texto.startswith("Olá, Vivian!") and "a@b.com" in texto

    def test_sem_servico_de_email_nao_falha(self, monkeypatch):
        monkeypatch.setattr(email_service, "configurado", lambda: False)
        assert auth.enviar_confirmacao_cadastro("a@b.com", "Vivian") is False

    def test_falha_no_envio_nao_impede_o_cadastro(self, monkeypatch):
        monkeypatch.setattr(email_service, "configurado", lambda: True)

        def quebra(*_):
            raise email_service.ErroEnvioEmail("fora do ar")

        monkeypatch.setattr(email_service, "enviar", quebra)
        assert auth.enviar_confirmacao_cadastro("a@b.com") is False


class TestBrevo:
    @pytest.fixture(autouse=True)
    def _limpa(self, monkeypatch):
        for nome in ("BREVO_API_KEY", "RESEND_API_KEY", "SMTP_HOST", "SMTP_USER",
                     "SMTP_PASSWORD", "SMTP_PORT", "EMAIL_FROM"):
            monkeypatch.delenv(nome, raising=False)

    def test_precisa_de_remetente(self, monkeypatch):
        monkeypatch.setenv("BREVO_API_KEY", "xkeysib-teste")
        assert not email_service.configurado()
        monkeypatch.setenv("EMAIL_FROM", "vivIA <vivia.app@gmail.com>")
        assert email_service.configurado()

    def test_envia_pela_api_e_tem_prioridade(self, monkeypatch):
        monkeypatch.setenv("BREVO_API_KEY", "xkeysib-teste")
        monkeypatch.setenv("RESEND_API_KEY", "re_teste")
        monkeypatch.setenv("EMAIL_FROM", "vivIA <vivia.app@gmail.com>")
        capturado = {}

        class Resposta:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        def falso_urlopen(pedido, timeout):
            capturado["url"] = pedido.full_url
            capturado["chave"] = pedido.get_header("Api-key")
            capturado["corpo"] = json.loads(pedido.data.decode())
            return Resposta()

        monkeypatch.setattr(email_service.urllib.request, "urlopen", falso_urlopen)
        email_service.enviar("qualquer@pessoa.com", "Assunto", "Texto")
        assert capturado["url"] == "https://api.brevo.com/v3/smtp/email"
        assert capturado["chave"] == "xkeysib-teste"
        assert capturado["corpo"]["sender"] == {"name": "vivIA", "email": "vivia.app@gmail.com"}
        assert capturado["corpo"]["to"] == [{"email": "qualquer@pessoa.com"}]

    def test_erro_de_rede_vira_erro_de_envio(self, monkeypatch):
        monkeypatch.setenv("BREVO_API_KEY", "xkeysib-teste")
        monkeypatch.setenv("EMAIL_FROM", "vivia.app@gmail.com")

        def quebra(*_a, **_k):
            raise email_service.urllib.error.URLError("sem rede")

        monkeypatch.setattr(email_service.urllib.request, "urlopen", quebra)
        with pytest.raises(email_service.ErroEnvioEmail):
            email_service.enviar("a@b.com", "x", "y")


@pytest.mark.usefixtures("banco")
class TestChaveDeApi:
    @pytest.fixture(autouse=True)
    def _sem_chaves_no_ambiente(self, monkeypatch):
        for nome in ("GROQ_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY"):
            monkeypatch.delenv(nome, raising=False)

    def test_aviso_some_ao_salvar_e_volta_ao_remover(self):
        estado = estado_logado(auth.registrar("a@b.com", "senha-forte-1"))
        assert estado.tem_chave_api is False
        estado.abrir_config()
        estado.set_nova_chave("groq", "gsk_chave_de_teste_123")
        estado.salvar_chave_provedor("groq")
        assert estado.tem_chave_api is True
        estado.remover_chave_provedor("groq")
        assert estado.tem_chave_api is False

    def test_login_ja_sabe_se_ha_chave(self):
        usuario = auth.registrar("a@b.com", "senha-forte-1")
        auth.salvar_chave(usuario.id, "google", "AIza-chave-de-teste")
        assert estado_logado(usuario).tem_chave_api is True

    def test_cada_provedor_tem_ajuda_e_link(self):
        usuario = auth.registrar("a@b.com", "senha-forte-1")
        linhas = auth.chaves_mascaradas(usuario.id)
        assert [linha["provedor"] for linha in linhas] == ["groq", "openai", "google", "anthropic"]
        for linha in linhas:
            assert linha["url"].startswith("https://") and linha["ajuda"] and linha["site"]
