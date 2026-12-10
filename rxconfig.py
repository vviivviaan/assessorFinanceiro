import os

import reflex as rx


def _url_do_banco() -> str:
    """URL do banco: SQLite local por padrão; em hospedagem, `DATABASE_URL`
    (Render/Neon/Railway) aponta pro PostgreSQL e TEM PRIORIDADE sobre `DB_URL`.

    A ordem importa: a imagem Docker antiga fixava DB_URL num SQLite dentro do
    container e, como DB_URL era lido primeiro, o Neon era ignorado e todas as
    contas sumiam a cada reinício do Render (o disco do plano gratuito é apagado).

    Provedores costumam entregar "postgres://..." ou "postgresql://...", e o
    SQLAlchemy precisa do driver explícito (psycopg2), então ajustamos."""
    url = os.getenv("DATABASE_URL") or os.getenv("DB_URL") or "sqlite:///reflex.db"
    if os.getenv("RENDER") and url.startswith("sqlite"):
        # No Render o disco é apagado a cada reinício/deploy: SQLite ali perde tudo.
        print(
            "[vivIA] ATENÇÃO: rodando no Render com SQLite. Contas e dados serão "
            "perdidos a cada reinício. Defina DATABASE_URL (Neon/PostgreSQL).",
            flush=True,
        )
    for prefixo in ("postgres://", "postgresql://"):
        if url.startswith(prefixo):
            return "postgresql+psycopg2://" + url[len(prefixo):]
    return url


config = rx.Config(
    app_name="assessor_financeiro",
    # Permite apontar pra um volume Docker (ex.: sqlite:////app/data/reflex.db)
    # sem mudar nada no dev local, que continua usando o padrão relativo.
    db_url=_url_do_banco(),
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
    ]
)