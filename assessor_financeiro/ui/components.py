"""Componentes visuais reutilizáveis (camada de apresentação / frontend).

Este arquivo só sabe desenhar a UI — toda a lógica de negócio vive em
`state.py` e `core/`. Se um dia vocês quiserem trocar o visual (cores,
layout dos balões, tipo de gráfico), é só mexer aqui.

Fase 7 (redesign visual + responsivo): paleta/formas inspiradas no mockup
de referência (header navy, cards brancos arredondados, chips/pills) e
layout responsivo via arrays de breakpoint do Reflex — cada prop de estilo
que recebe uma lista `[mobile, mobile, desktop]` usa o valor certo conforme
a largura da tela, sem precisar de JS nem de estado extra.
"""
import reflex as rx
from reflex.constants import EventTriggers
from reflex_base.event import EventHandler

from assessor_financeiro.state import AdvisorState
from assessor_financeiro.config import (
    MODO_MULTIEMPRESA,
    MODO_PESSOAL,
    COR_NAVY,
    COR_NAVY_SUAVE,
    COR_VERDE,
    COR_VERDE_BG,
    COR_VERMELHO,
    COR_VERMELHO_BG,
    COR_ALERTA,
    COR_ALERTA_BG,
    RAIO_CARD,
    SOMBRA_CARD,
)


def _card(*children, **kwargs) -> rx.Component:
    """Card branco arredondado padrão (base de quase todo bloco do app)."""
    estilo = dict(
        background_color="white",
        border_radius=RAIO_CARD,
        box_shadow=SOMBRA_CARD,
        padding="1.25em",
        width="100%",
        spacing="3",
        align_items="stretch",
    )
    estilo.update(kwargs)
    return rx.vstack(*children, **estilo)


def agent_avatar() -> rx.Component:
    """Avatar circular da vivIA, exibido ao lado das mensagens do agente."""
    return rx.box(
        rx.text("💰", font_size="0.95em"),
        width="28px",
        height="28px",
        min_width="28px",
        border_radius="50%",
        background_color=COR_NAVY,
        display="flex",
        align_items="center",
        justify_content="center",
        flex_shrink="0",
    )


def _chat_bubble(message: dict) -> rx.Component:
    """Um balão de mensagem do chat, estilizado conforme o remetente (user/agente)."""
    is_user = message["role"] == "user"
    bolha = rx.box(
        rx.markdown(
            message["content"],
            use_math=False,
            use_katex=False,
            font_size="0.95em",
        ),
        background_color=rx.cond(is_user, COR_NAVY, "#f2f4fa"),
        color=rx.cond(is_user, "white", "#1a2540"),
        padding_left="1em",
        padding_right="1em",
        padding_top="none",
        padding_bottom="none",
        border=rx.cond(is_user, "none", "1px solid #e7e9f5"),
        border_radius=rx.cond(
            is_user,
            "16px 16px 2px 16px",  # Canto inferior direito reto para o Usuário
            "16px 16px 16px 2px",  # Canto inferior esquerdo reto para a IA
        ),
        box_shadow=rx.cond(is_user, "0 2px 6px rgba(20,42,92,0.25)", "none"),
        max_width="100%",
    )
    return rx.cond(
        is_user,
        rx.box(
            bolha,
            margin_y="0.5em",
            align_self="flex-end",
            max_width="80%",
        ),
        rx.hstack(
            agent_avatar(),
            bolha,
            spacing="2",
            align_items="flex-end",
            margin_y="0.5em",
            align_self="flex-start",
            max_width="85%",
        ),
    )


def confirmation_card(content: str) -> rx.Component:
    """Card de confirmação exibido quando o agente extrator detecta e salva
    novas transações automaticamente a partir do texto do chat."""
    return rx.box(
        rx.hstack(
            rx.icon("circle-check", size=18, color=COR_VERDE, flex_shrink="0"),
            rx.markdown(content, use_math=False, use_katex=False, font_size="0.9em"),
            spacing="2",
            align_items="start",
        ),
        background_color=COR_VERDE_BG,
        border_radius="16px",
        padding="0.75em 1em",
        margin_y="0.5em",
        align_self="center",
        max_width="90%",
        width="fit-content",
    )


def warning_card(content: str) -> rx.Component:
    """Card de alerta (ex.: estouro de orçamento/meta). Ainda sem gatilho
    automático — o componente já existe pronto para quando houver dados de
    orçamento/meta no app (Fase 6 [Futuro])."""
    return rx.box(
        rx.hstack(
            rx.icon("triangle-alert", size=18, color=COR_ALERTA, flex_shrink="0"),
            rx.markdown(content, use_math=False, use_katex=False, font_size="0.9em"),
            spacing="2",
            align_items="start",
        ),
        background_color=COR_ALERTA_BG,
        border_radius="16px",
        padding="0.75em 1em",
        margin_y="0.5em",
        align_self="center",
        max_width="90%",
        width="fit-content",
    )


def message_bubble(message: dict) -> rx.Component:
    """Roteia cada mensagem do histórico para o visual certo, conforme o
    'role' salvo no banco: confirmação de transação, alerta, ou balão normal."""
    return rx.cond(
        message["role"] == "confirmation",
        confirmation_card(message["content"]),
        rx.cond(
            message["role"] == "warning",
            warning_card(message["content"]),
            _chat_bubble(message),
        ),
    )


def _badge_modo() -> rx.Component:
    """Chip ao lado do logo — mostra 'Pessoal' ou o nome do cliente ativo no
    modo Assessor Financeiro (multiempresa), pra ficar sempre claro em qual
    espaço de dados você está (Fase 7)."""
    texto = rx.cond(
        AdvisorState.modo_app == MODO_MULTIEMPRESA,
        AdvisorState.cliente_ativo_nome,
        "Pessoal",
    )
    return rx.box(
        rx.text(texto, size="1", weight="bold"),
        background_color="rgba(255,255,255,0.15)",
        color="white",
        padding="0.15em 0.65em",
        border_radius="999px",
    )


def _botao_header(icone: str, rotulo: str, **props) -> rx.Component:
    """Botão do header navy: ícone sempre visível, rótulo só no desktop."""
    return rx.button(
        rx.icon(icone, size=16),
        rx.text(rotulo, display=["none", "none", "block"]),
        variant="ghost",
        size="2",
        cursor="pointer",
        style={"color": "rgba(255,255,255,0.85)"},
        _hover={"background_color": "rgba(255,255,255,0.14)"},
        **props,
    )


def _botao_zerar_dados() -> rx.Component:
    """'Zerar Dados' apaga TODAS as transações e conversas do perfil aberto e
    não tem volta, então pede confirmação antes (um clique sem querer no
    header não pode custar o histórico inteiro)."""
    return rx.alert_dialog.root(
        rx.alert_dialog.trigger(_botao_header("trash-2", "Zerar Dados")),
        rx.alert_dialog.content(
            rx.alert_dialog.title("Zerar todos os dados?"),
            rx.alert_dialog.description(
                "Todas as transações e conversas deste perfil serão apagadas. "
                "Não dá para desfazer. Se quiser guardar uma cópia, use antes o "
                "botão Exportar da aba Relatórios."
            ),
            rx.flex(
                rx.alert_dialog.cancel(rx.button("Cancelar", variant="soft", color_scheme="gray")),
                rx.alert_dialog.action(
                    rx.button("Zerar tudo", color_scheme="red", on_click=AdvisorState.clear_chat)
                ),
                spacing="3",
                justify="end",
                margin_top="1em",
            ),
        ),
    )


def app_header() -> rx.Component:
    """Header navy fixo no topo do app: logo 'vivIA' + badge do perfil +
    ações (trocar de modo, configurações, zerar dados, sair). Aparece uma vez
    só, acima de todas as abas (Fase 7)."""
    return rx.hstack(
        rx.hstack(
            rx.box(
                rx.text("💰", font_size="1.05em"),
                width="34px",
                height="34px",
                border_radius="10px",
                background_color="rgba(255,255,255,0.15)",
                display="flex",
                align_items="center",
                justify_content="center",
                flex_shrink="0",
            ),
            rx.heading("vivIA", size="5", color="white"),
            _badge_modo(),
            spacing="2",
            align_items="center",
        ),
        rx.cond(
            AdvisorState.modo_app == MODO_MULTIEMPRESA,
            rx.button(
                rx.icon("arrow-left", size=16),
                "Clientes",
                on_click=AdvisorState.voltar_para_clientes,
                variant="ghost",
                size="2",
                cursor="pointer",
                style={"color": "rgba(255,255,255,0.85)"},
                _hover={"background_color": "rgba(255,255,255,0.14)"},
            ),
            rx.fragment(),
        ),
        rx.spacer(),
        _botao_header("repeat", "Trocar de modo", on_click=AdvisorState.trocar_modo),
        _botao_header("key-round", "Configurações", on_click=AdvisorState.abrir_config),
        _botao_zerar_dados(),
        _botao_header("log-out", "Sair", on_click=AdvisorState.sair),
        width="100%",
        max_width="1200px",
        align_items="center",
        padding=["0.85em 1em", "0.85em 1em", "0.9em 1.5em"],
        background_color=COR_NAVY,
        border_radius="0 0 22px 22px",
        flex_shrink="0",
    )


def _pill_entrada_saida(label: str, valor_fmt, is_credito: bool) -> rx.Component:
    """Sub-card 'Entradas'/'Saídas' do resumo do Dashboard: ícone circular +
    rótulo + valor, sobre um fundo levemente tingido de verde/vermelho."""
    cor = rx.cond(is_credito, COR_VERDE, COR_VERMELHO)
    cor_bg = rx.cond(is_credito, COR_VERDE_BG, COR_VERMELHO_BG)
    icone = rx.cond(is_credito, "arrow-up-right", "arrow-down-right")
    return rx.hstack(
        rx.box(
            rx.icon(icone, size=14, color="white"),
            width="30px",
            height="30px",
            border_radius="50%",
            background_color=cor,
            display="flex",
            align_items="center",
            justify_content="center",
            flex_shrink="0",
        ),
        rx.vstack(
            rx.text(label, size="1", color="var(--gray-9)"),
            rx.text(valor_fmt, size="3", weight="bold", color="#1a2540"),
            spacing="0",
            align_items="start",
        ),
        spacing="2",
        align_items="center",
        background_color=cor_bg,
        border_radius="14px",
        padding="0.6em 0.8em",
        flex="1",
    )


def _resumo_geral_card() -> rx.Component:
    """Card de resumo: saldo geral + badge Positivo/Negativo + pills de
    Entradas/Saídas + barra de progresso (% já gasto do que entrou)."""
    positivo = AdvisorState.saldo_atual >= 0
    cor_saldo = rx.cond(positivo, COR_VERDE, COR_VERMELHO)
    return _card(
        rx.hstack(
            rx.text("Saldo geral", size="2", color="var(--gray-9)"),
            rx.spacer(),
            rx.box(
                rx.text(
                    rx.cond(positivo, "Positivo", "Negativo"),
                    size="1",
                    weight="bold",
                ),
                background_color=rx.cond(positivo, COR_VERDE_BG, COR_VERMELHO_BG),
                color=cor_saldo,
                padding="0.2em 0.7em",
                border_radius="999px",
            ),
            width="100%",
            align_items="center",
        ),
        rx.heading(AdvisorState.saldo_fmt, size="8", color=cor_saldo),
        rx.hstack(
            _pill_entrada_saida("Entradas", AdvisorState.receitas_fmt, True),
            _pill_entrada_saida("Saídas", AdvisorState.gastos_fmt, False),
            spacing="2",
            width="100%",
        ),
        rx.box(
            rx.box(
                width=f"{AdvisorState.percentual_gasto}%",
                height="100%",
                background_color=COR_NAVY,
                border_radius="999px",
            ),
            width="100%",
            height="8px",
            background_color="var(--gray-4)",
            border_radius="999px",
            overflow="hidden",
        ),
        rx.hstack(
            rx.text("Você já gastou", size="2", color="var(--gray-9)"),
            rx.text(f"{AdvisorState.percentual_gasto}%", size="2", weight="bold", color="var(--gray-9)"),
            rx.text("do que recebeu", size="2", color="var(--gray-9)"),
            spacing="1",
        ),
        spacing="3",
    )


def _categoria_row(item: dict) -> rx.Component:
    """Uma linha da lista de categorias abaixo do gráfico: bolinha colorida + nome + valor."""
    return rx.hstack(
        rx.box(width="10px", height="10px", border_radius="50%", background_color=item["fill"]),
        rx.text(item["name"], size="2"),
        rx.spacer(),
        rx.text(item["value_fmt"], size="2", weight="bold"),
        width="100%",
        align_items="center",
    )


def _grafico_rosca_categorias() -> rx.Component:
    """Gráfico de rosca (donut) com a distribuição de gastos por categoria,
    com o total gasto centralizado (como no mockup de referência)."""
    return rx.box(
        rx.recharts.pie_chart(
            rx.recharts.pie(
                data=AdvisorState.chart_data,
                data_key="value",
                name_key="name",
                cx="50%",
                cy="50%",
                inner_radius=62,
                outer_radius=95,
                fill="#8884d8",
                stroke="white",
                stroke_width=2,
            ),
            rx.recharts.tooltip(),
            height=230,
            width="100%",
        ),
        rx.vstack(
            rx.text("Total", size="1", color="var(--gray-9)"),
            rx.text(AdvisorState.gastos_fmt, size="4", weight="bold", color=COR_NAVY),
            spacing="0",
            align_items="center",
            position="absolute",
            top="50%",
            left="50%",
            transform="translate(-50%, -52%)",
            pointer_events="none",
        ),
        position="relative",
        width="100%",
    )


def _categorias_card() -> rx.Component:
    """Card 'Gastos por categoria': donut + legenda, usado no Dashboard e
    reaproveitado (mesmo visual) na aba de Relatórios."""
    return _card(
        rx.hstack(
            rx.text("Gastos por categoria", size="3", weight="bold", color="#1a2540"),
            spacing="2",
            align_items="center",
        ),
        _grafico_rosca_categorias(),
        rx.vstack(
            rx.foreach(AdvisorState.category_list, _categoria_row),
            spacing="2",
            width="100%",
        ),
    )


def _mini_transacao_icone(is_credito) -> rx.Component:
    """Ícone quadrado arredondado (entrada/saída) usado nas listas de transações."""
    cor = rx.cond(is_credito, COR_VERDE, COR_VERMELHO)
    cor_bg = rx.cond(is_credito, COR_VERDE_BG, COR_VERMELHO_BG)
    icone = rx.cond(is_credito, "arrow-up-right", "arrow-down-right")
    return rx.box(
        rx.icon(icone, size=16, color=cor),
        width="38px",
        height="38px",
        min_width="38px",
        border_radius="12px",
        background_color=cor_bg,
        display="flex",
        align_items="center",
        justify_content="center",
        flex_shrink="0",
    )


def _mini_transacao_row(item: dict) -> rx.Component:
    """Linha compacta de transação, usada na mini-lista do Dashboard."""
    cor = rx.cond(item["is_credito"], COR_VERDE, COR_VERMELHO)
    return rx.hstack(
        _mini_transacao_icone(item["is_credito"]),
        rx.vstack(
            rx.text(item["category"], size="2", weight="medium", color="#1a2540"),
            rx.text(item["hora"], size="1", color="var(--gray-9)"),
            spacing="0",
            align_items="start",
        ),
        rx.spacer(),
        rx.text(item["amount_fmt_signed"], size="2", weight="bold", color=cor),
        width="100%",
        align_items="center",
    )


def _ultimas_transacoes_card() -> rx.Component:
    """Card 'Últimas transações' do Dashboard — as 5 mais recentes."""
    return _card(
        rx.text("Últimas transações", size="3", weight="bold", color="#1a2540"),
        rx.foreach(AdvisorState.ultimas_transacoes, _mini_transacao_row),
    )


def _dashboard_vazio() -> rx.Component:
    """Estado vazio: nenhuma transação ainda — orienta a usuária a começar pelo chat."""
    return _card(
        rx.vstack(
            rx.icon("sparkles", size=32, color="var(--gray-8)"),
            rx.text("Nenhuma transação ainda.", weight="bold", color="var(--gray-10)"),
            rx.text(
                "Conte pra vivIA no chat um gasto ou um recebimento — ex.: "
                '"gastei 50 reais no mercado" — e o painel aparece aqui.',
                size="2",
                color="var(--gray-9)",
                text_align="center",
            ),
            spacing="2",
            align_items="center",
            justify="center",
            padding_y="2em",
            width="100%",
        ),
    )


def dashboard_panel() -> rx.Component:
    """Painel de visão geral: saldo, entradas/saídas, distribuição por
    categoria e últimas transações — em cards brancos sobre o fundo claro
    do app (Fase 7). No desktop fica fixo à esquerda; no celular vira uma
    aba (ver `right_panel`)."""
    return rx.box(
        rx.cond(
            AdvisorState.transacoes_todas.length() > 0,
            rx.vstack(
                _resumo_geral_card(),
                rx.cond(AdvisorState.chart_data.length() > 0, _categorias_card(), rx.fragment()),
                _ultimas_transacoes_card(),
                width="100%",
                spacing="3",
                padding_bottom="1.5em",
            ),
            _dashboard_vazio(),
        ),
        width="100%",
        height="100%",
        overflow_y="auto",
        padding_right="0.25em",
    )


def chat_loading_indicator() -> rx.Component:
    """Balão de 'pensando...' exibido enquanto o agente processa a resposta."""
    return rx.cond(
        AdvisorState.is_loading,
        rx.box(
            rx.hstack(
                rx.spinner(size="2"),
                rx.text(
                    "Processando e consultando ferramentas...",
                    color="var(--gray-9)",
                    font_size="0.9em",
                    font_style="italic",
                ),
                spacing="3",
                align_items="center",
            ),
            background_color="#f2f4fa",
            padding="1em",
            border_radius="14px",
            margin_y="0.5em",
            align_self="flex-start",
            border="1px dashed #c7cee3",
        ),
    )


def origem_importacao_seletor() -> rx.Component:
    """Escolha do que o próximo arquivo é: extrato da conta ou fatura do cartão."""
    return rx.segmented_control.root(
        rx.segmented_control.item("Extrato", value="extrato"),
        rx.segmented_control.item("Fatura de cartão", value="fatura"),
        value=AdvisorState.origem_importacao,
        on_change=AdvisorState.set_origem_importacao,
        size="1",
    )


def upload_button() -> rx.Component:
    """Botão de anexo/upload de extrato (CSV, XLSX, OFX/QFX ou PDF), com drag-and-drop."""
    return rx.upload(
        rx.button(
            rx.hstack(
                rx.icon("paperclip", size=18),
                align="center",
                width="100%",
            ),
            loading=AdvisorState.is_uploading,
            disabled=False,
            size="3",
            type="button",
            color=COR_NAVY,
            background_color="var(--gray-1)",
            high_contrast=True,
            cursor="pointer",
            width="100%",
            radius="large",
            border="none",
            margin="none",
            padding="none",
            _hover={"background_color": COR_NAVY, "color": "white"},
        ),
        rx.cond(AdvisorState.is_uploading, rx.spinner(size="2")),
        id="csv_upload",
        multiple=False,
        accept={
            "text/csv": [".csv"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
            "application/vnd.ms-excel": [".xls"],
            "application/x-ofx": [".ofx", ".qfx"],
            "application/pdf": [".pdf"],
        },
        max_files=1,
        on_drop=AdvisorState.handle_upload(rx.upload_files(upload_id="csv_upload")),
        border="none",
        padding="0",
        _hover={
            "cursor": "pointer",
            "opacity": 0.9,
            "transform": "scale(1.2)",
            "transition": "transform 0.1s ease",
        },
    )


def open_finance_button() -> rx.Component:
    """Botão da PoC de Open Finance: importa transações via um fluxo simulado
    de consentimento/autorização, fiel ao contrato oficial (ver `core/open_finance/`)."""
    return rx.button(
        rx.icon("landmark", size=18),
        on_click=AdvisorState.conectar_open_finance,
        loading=AdvisorState.is_uploading,
        disabled=AdvisorState.is_uploading,
        size="3",
        type="button",
        color=COR_NAVY,
        background_color="var(--gray-1)",
        high_contrast=True,
        cursor="pointer",
        radius="large",
        border="none",
        margin="none",
        padding="none",
        _hover={"background_color": COR_NAVY, "color": "white"},
        title="Conectar Open Finance (PoC)",
    )


def chat_input_form() -> rx.Component:
    """Formulário de envio de mensagem (permite usar Enter para enviar)."""
    return rx.form(
        rx.vstack(
            rx.hstack(
                rx.text("Anexar:", size="1", color="var(--gray-9)"),
                origem_importacao_seletor(),
                rx.text(
                    "CSV, XLSX, OFX ou PDF",
                    size="1",
                    color="var(--gray-9)",
                    display=["none", "none", "block"],
                ),
                spacing="2",
                align_items="center",
            ),
            rx.hstack(
                upload_button(),
                open_finance_button(),
                rx.input(
                    name="chat_input",  # Nome que o form_data vai capturar
                    placeholder="Ex: Gastei 150 no borracheiro...",
                    width="75%",
                    size="3",
                ),
                rx.button(
                    rx.icon("send", size=22),
                    loading=AdvisorState.is_loading,
                    size="3",
                    variant="solid",
                    _hover={
                        "cursor": "pointer",
                        "opacity": 0.9,
                        "transform": "scale(1.2)",
                        "transition": "transform 0.1s ease",
                    },
                    type="submit",
                    width="10%",
                    background_color=COR_VERDE,
                    cursor="pointer",
                ),
                width="100%",
            ),
            width="100%",
            spacing="2",
        ),
        on_submit=AdvisorState.submit_message,
        reset_on_submit=True,
        width="100%",
        flex_shrink="0",
    )


def _conversa_row(conversa: dict) -> rx.Component:
    """Uma linha da lista de conversas: clicar abre a conversa; a lixeira
    (com confirmação) apaga só as mensagens dela."""
    ativa = AdvisorState.conversa_ativa_id == conversa["conversa_id"]
    return rx.hstack(
        rx.hstack(
            rx.icon("message-square", size=16, color=COR_NAVY),
            rx.text(
                conversa["titulo"],
                size="2",
                weight=rx.cond(ativa, "bold", "regular"),
                color="#1a2540",
                overflow="hidden",
                text_overflow="ellipsis",
                white_space="nowrap",
            ),
            spacing="2",
            align_items="center",
            flex="1",
            min_width="0",
            cursor="pointer",
            on_click=AdvisorState.selecionar_conversa(conversa["conversa_id"]),
        ),
        rx.alert_dialog.root(
            rx.alert_dialog.trigger(
                rx.icon_button(
                    rx.icon("trash-2", size=14),
                    variant="ghost",
                    size="1",
                    color_scheme="red",
                    aria_label="Excluir conversa",
                )
            ),
            rx.alert_dialog.content(
                rx.alert_dialog.title("Excluir conversa?"),
                rx.alert_dialog.description(
                    "As mensagens desta conversa serão apagadas. "
                    "Suas transações e o painel não são afetados."
                ),
                rx.flex(
                    rx.alert_dialog.cancel(rx.button("Cancelar", variant="soft", color_scheme="gray")),
                    rx.alert_dialog.action(
                        rx.button(
                            "Excluir",
                            color_scheme="red",
                            on_click=AdvisorState.excluir_conversa(conversa["conversa_id"]),
                        )
                    ),
                    spacing="3",
                    justify="end",
                    margin_top="1em",
                ),
            ),
        ),
        width="100%",
        align_items="center",
        padding="0.5em 0.75em",
        border_radius="10px",
        background_color=rx.cond(ativa, COR_NAVY_SUAVE, "transparent"),
        _hover={"background_color": COR_NAVY_SUAVE},
    )


def conversas_barra() -> rx.Component:
    """Faixa no topo do chat: título da conversa atual, botão "Nova conversa"
    e botão que abre a lista das conversas antigas (Fase 5)."""
    return rx.vstack(
        rx.hstack(
            rx.text(
                AdvisorState.conversa_ativa_titulo,
                size="2",
                weight="bold",
                color="#1a2540",
                overflow="hidden",
                text_overflow="ellipsis",
                white_space="nowrap",
                flex="1",
                min_width="0",
            ),
            rx.button(
                rx.icon("history", size=16),
                rx.text("Conversas", display=["none", "none", "block"]),
                on_click=AdvisorState.alternar_conversas,
                variant="soft",
                size="2",
            ),
            rx.button(
                rx.icon("plus", size=16),
                rx.text("Nova conversa", display=["none", "none", "block"]),
                on_click=AdvisorState.nova_conversa,
                disabled=AdvisorState.is_loading | AdvisorState.is_uploading,
                size="2",
            ),
            width="100%",
            spacing="2",
            align_items="center",
        ),
        rx.cond(
            AdvisorState.mostrar_conversas,
            rx.vstack(
                rx.foreach(AdvisorState.conversas, _conversa_row),
                width="100%",
                spacing="1",
                max_height="220px",
                overflow_y="auto",
                padding="0.4em",
                background_color="white",
                border="1px solid #e7e9f5",
                border_radius="14px",
            ),
            rx.fragment(),
        ),
        width="100%",
        spacing="2",
        flex_shrink="0",
    )


def aviso_sem_chave() -> rx.Component:
    """Faixa acima do campo de mensagem quando a conta não tem chave de API:
    deixa claro, antes mesmo de escrever, por que a assessora não responderia."""
    return rx.cond(
        AdvisorState.tem_chave_api,
        rx.fragment(),
        rx.hstack(
            rx.icon("key-round", size=18, color="#b45309", flex_shrink="0"),
            rx.text(
                rx.text.strong("Falta uma chave de API. "),
                "Para a assessora responder, cadastre a chave de um provedor de IA "
                "(o Groq e o Gemini têm plano gratuito).",
                size="2",
                color="#7c2d12",
            ),
            rx.spacer(),
            rx.button(
                "Cadastrar chave",
                on_click=AdvisorState.abrir_config,
                size="2",
                color_scheme="amber",
                flex_shrink="0",
                cursor="pointer",
            ),
            width="100%",
            align_items="center",
            spacing="3",
            padding="0.75em 1em",
            background_color="#fffbeb",
            border="1px solid #fcd34d",
            border_radius="12px",
            flex_wrap=["wrap", "wrap", "nowrap"],
            flex_shrink="0",
        ),
    )


def chat_panel() -> rx.Component:
    """Conteúdo da aba Chat: histórico de mensagens + formulário. O header
    (logo/badge/zerar dados) agora é único e fica em `app_header()`, acima
    de todas as abas (Fase 7)."""
    return rx.vstack(
        conversas_barra(),
        rx.auto_scroll(
            rx.vstack(
                rx.foreach(AdvisorState.chat_history, message_bubble),
                chat_loading_indicator(),
                padding_bottom="2em",
            ),
            flex="1",
            min_height="0",
            width="100%",
            border="1px solid #e7e9f5",
            scroll_behavior="smooth",
            padding_left="1.5em",
            padding_right="1.5em",
            border_radius=RAIO_CARD,
            background_color="#fafbfd",
        ),
        aviso_sem_chave(),
        chat_input_form(),
        width="100%",
        height="100%",
    )


def _tipo_chip(label: str, valor: str) -> rx.Component:
    """Botão do filtro de tipo (Todas/Entradas/Saidas) — destacado quando ativo."""
    ativo = AdvisorState.filtro_transacoes_tipo == valor
    return rx.button(
        label,
        on_click=AdvisorState.set_filtro_tipo(valor),
        size="2",
        variant="ghost",
        cursor="pointer",
        color=rx.cond(ativo, "white", "var(--gray-10)"),
        background_color=rx.cond(ativo, COR_NAVY, "transparent"),
        border_radius="999px",
        padding="0.4em 1em",
        _hover={"background_color": rx.cond(ativo, COR_NAVY, "var(--gray-4)")},
    )


def _filtros_transacoes() -> rx.Component:
    """Linha de filtros da aba de Transações: tipo (chips segmentados) + mês (select)."""
    return rx.hstack(
        rx.hstack(
            _tipo_chip("Todas", "Todas"),
            _tipo_chip("Entradas", "Entradas"),
            _tipo_chip("Saídas", "Saidas"),
            spacing="1",
            background_color="var(--gray-3)",
            border_radius="999px",
            padding="0.25em",
        ),
        rx.spacer(),
        rx.select.root(
            rx.select.trigger(placeholder="Mês", size="2"),
            rx.select.content(
                rx.foreach(
                    AdvisorState.meses_disponiveis,
                    lambda opcao: rx.select.item(opcao["label"], value=opcao["value"]),
                ),
            ),
            value=AdvisorState.filtro_transacoes_mes,
            on_change=AdvisorState.set_filtro_mes,
        ),
        width="100%",
        align_items="center",
        padding_bottom="0.75em",
        flex_shrink="0",
        flex_wrap="wrap",
        gap="0.5em",
    )


def _botao_excluir_transacao(item: dict) -> rx.Component:
    """Lixeira de uma transação — para corrigir um lançamento errado sem
    depender do chat. Só pede a confirmação (`_dialogo_excluir_transacao`)."""
    return rx.icon_button(
        rx.icon("trash-2", size=14),
        on_click=AdvisorState.pedir_exclusao_transacao(item["id"]),
        variant="ghost",
        size="1",
        color_scheme="gray",
        cursor="pointer",
        aria_label="Excluir transação",
    )


def _dialogo_excluir_transacao() -> rx.Component:
    """Confirmação de exclusão, única para a aba inteira: antes havia um
    diálogo embutido em CADA linha, o que multiplicava a página por centenas
    de transações. Agora a linha só diz qual transação é, e este diálogo abre."""
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title("Excluir transação?"),
            rx.alert_dialog.description(
                rx.text(AdvisorState.exclusao_transacao_descricao, weight="bold"),
                rx.text(
                    "Ela some do saldo, dos gráficos e dos relatórios. Não dá para desfazer.",
                    size="2",
                    margin_top="0.5em",
                ),
            ),
            rx.flex(
                rx.alert_dialog.cancel(
                    rx.button(
                        "Cancelar",
                        variant="soft",
                        color_scheme="gray",
                        on_click=AdvisorState.cancelar_exclusao_transacao,
                    )
                ),
                rx.alert_dialog.action(
                    rx.button(
                        "Excluir",
                        color_scheme="red",
                        on_click=AdvisorState.confirmar_exclusao_transacao,
                    )
                ),
                spacing="3",
                justify="end",
                margin_top="1em",
            ),
        ),
        open=AdvisorState.exclusao_transacao_id != 0,
        on_open_change=AdvisorState.set_dialogo_exclusao_aberto,
    )


def _transacao_row(item: dict) -> rx.Component:
    """Uma linha da lista de transações: ícone quadrado, categoria, hora e valor."""
    cor = rx.cond(item["is_credito"], COR_VERDE, COR_VERMELHO)
    return rx.hstack(
        _mini_transacao_icone(item["is_credito"]),
        rx.vstack(
            rx.text(item["category"], size="2", weight="medium", color="#1a2540"),
            rx.text(item["hora"], size="1", color="var(--gray-9)"),
            spacing="0",
            align_items="start",
        ),
        rx.spacer(),
        rx.text(item["amount_fmt_signed"], size="2", weight="bold", color=cor),
        _botao_excluir_transacao(item),
        width="100%",
        align_items="center",
        padding_y="0.6em",
        border_bottom="1px solid var(--gray-4)",
    )


def _grupo_dia(grupo: dict) -> rx.Component:
    """Um bloco de transações do mesmo dia, com o rótulo do dia (Hoje/Ontem/data) no topo."""
    return rx.vstack(
        rx.text(
            grupo["rotulo"],
            size="2",
            weight="bold",
            color="var(--gray-9)",
            padding_top="0.75em",
            padding_bottom="0.25em",
        ),
        rx.foreach(grupo["itens"], _transacao_row),
        width="100%",
        spacing="0",
        align_items="start",
    )


def _transacoes_vazio() -> rx.Component:
    """Estado vazio da aba de Transações — nenhum resultado para o filtro atual."""
    return rx.vstack(
        rx.icon("inbox", size=32, color="var(--gray-8)"),
        rx.text("Nenhuma transação encontrada para esse filtro.", color="var(--gray-9)", size="2"),
        spacing="2",
        align_items="center",
        justify="center",
        padding_y="3em",
        width="100%",
    )


def transacoes_panel() -> rx.Component:
    """Conteúdo da aba Transações: filtros + lista completa agrupada por dia."""
    return rx.vstack(
        _filtros_transacoes(),
        _dialogo_excluir_transacao(),
        rx.box(
            rx.cond(
                AdvisorState.transacoes_agrupadas.length() > 0,
                rx.vstack(
                    rx.foreach(AdvisorState.transacoes_agrupadas, _grupo_dia),
                    width="100%",
                    spacing="1",
                ),
                _transacoes_vazio(),
            ),
            flex="1",
            min_height="0",
            width="100%",
            overflow_y="auto",
            border="1px solid #e7e9f5",
            border_radius=RAIO_CARD,
            background_color="#fafbfd",
            padding_left="1.5em",
            padding_right="1.5em",
            scroll_behavior="smooth",
        ),
        width="100%",
        height="100%",
    )


class _BarChartClicavel(rx.recharts.BarChart):
    """BarChart cujo `on_click` entrega ao handler o estado do clique (o
    Recharts manda `activeTooltipIndex`/`activeLabel` do mês clicado). O
    `on_click` padrão do Reflex não passa nenhum argumento. O nome da classe
    precisa ser `BarChart` pro ResponsiveContainer aceitá-la como filha."""

    on_click: EventHandler[lambda e0: [e0]]

    @classmethod
    def get_event_triggers(cls):
        return {**super().get_event_triggers(), EventTriggers.ON_CLICK: lambda e0: [e0]}


_BarChartClicavel.__name__ = "BarChart"
_BarChartClicavel.__qualname__ = "BarChart"


def _grafico_barras_mensal() -> rx.Component:
    """Gráfico de barras: Entradas (verde) x Saídas (vermelho) nos últimos 6 meses.
    Clicar em um mês filtra o donut de categorias abaixo para aquele mês; com um
    mês selecionado, os demais ficam em verde/vermelho claro e ele em cor cheia."""
    # Sem seleção: todas as barras em cor cheia. Com seleção: as outras clareiam.
    tem_selecao = AdvisorState.relatorio_mes_selecionado != ""
    verde_base = rx.cond(tem_selecao, "#b4e3c2", COR_VERDE)
    vermelho_base = rx.cond(tem_selecao, "#f3bcb7", COR_VERMELHO)
    grafico = _BarChartClicavel.create(
        rx.recharts.cartesian_grid(stroke_dasharray="3 3"),
        rx.recharts.x_axis(data_key="mes"),
        rx.recharts.y_axis(),
        rx.recharts.bar(
            data_key="Entradas", stack_id="e", fill=verde_base,
            radius=[4, 4, 0, 0], cursor="pointer",
        ),
        rx.recharts.bar(
            data_key="EntradasSel", name="Entradas", stack_id="e", fill=COR_VERDE,
            radius=[4, 4, 0, 0], cursor="pointer", legend_type="none",
        ),
        rx.recharts.bar(
            data_key="Saidas", stack_id="s", fill=vermelho_base,
            radius=[4, 4, 0, 0], cursor="pointer",
        ),
        rx.recharts.bar(
            data_key="SaidasSel", name="Saidas", stack_id="s", fill=COR_VERMELHO,
            radius=[4, 4, 0, 0], cursor="pointer", legend_type="none",
        ),
        rx.recharts.legend(),
        rx.recharts.tooltip(),
        data=AdvisorState.relatorio_mensal_destaque,
        on_click=AdvisorState.selecionar_mes_relatorio,
        height=260,
        width="100%",
    )
    # Sem o contorno preto de foco que o navegador desenha em volta do
    # gráfico depois do clique (o destaque do mês já é a cor das barras).
    return rx.box(grafico, width="100%", style={"& *:focus": {"outline": "none"}})


def _insight_card() -> rx.Component:
    """Card com o insight em linguagem natural sobre os gastos do mês atual,
    com o avatar da vivIA (como no mockup de referência)."""
    return rx.hstack(
        agent_avatar(),
        rx.markdown(
            AdvisorState.insight_texto,
            use_math=False,
            use_katex=False,
            font_size="0.9em",
        ),
        spacing="2",
        align_items="start",
        background_color="white",
        border_radius=RAIO_CARD,
        box_shadow=SOMBRA_CARD,
        padding="1em 1.1em",
        width="100%",
    )


def _relatorios_vazio() -> rx.Component:
    """Estado vazio da aba de Relatórios — nenhuma transação registrada ainda."""
    return rx.vstack(
        rx.icon("chart-no-axes-combined", size=32, color="var(--gray-8)"),
        rx.text(
            "Ainda não há dados suficientes para gerar relatórios.",
            color="var(--gray-9)",
            size="2",
        ),
        spacing="2",
        align_items="center",
        justify="center",
        padding_y="3em",
        width="100%",
    )


def _grafico_rosca_categorias_mes() -> rx.Component:
    """Gráfico de rosca filtrado pelo mês selecionado no gráfico de barras."""
    return rx.box(
        rx.recharts.pie_chart(
            rx.recharts.pie(
                data=AdvisorState.relatorio_chart_data_mes,
                data_key="value",
                name_key="name",
                cx="50%",
                cy="50%",
                inner_radius=62,
                outer_radius=95,
                fill="#8884d8",
                stroke="white",
                stroke_width=2,
            ),
            rx.recharts.tooltip(),
            height=230,
            width="100%",
        ),
        rx.vstack(
            rx.text("Total", size="1", color="var(--gray-9)"),
            rx.text(AdvisorState.relatorio_gastos_fmt_mes, size="4", weight="bold", color=COR_NAVY),
            spacing="0",
            align_items="center",
            position="absolute",
            top="50%",
            left="50%",
            transform="translate(-50%, -52%)",
            pointer_events="none",
        ),
        position="relative",
        width="100%",
    )


def _categorias_mes_card() -> rx.Component:
    """Card 'Gastos por categoria' filtrado por um mês específico, com título
    indicando o mês e botão para voltar à visão geral."""
    return _card(
        rx.hstack(
            rx.text(
                "Gastos por categoria · ",
                rx.text.span(
                    AdvisorState.relatorio_mes_label,
                    weight="bold",
                    color=COR_NAVY,
                ),
                size="3",
                weight="bold",
                color="#1a2540",
            ),
            rx.spacer(),
            rx.button(
                rx.icon("x", size=14),
                "Ver geral",
                on_click=AdvisorState.limpar_selecao_mes_relatorio,
                variant="ghost",
                size="1",
                cursor="pointer",
                color="var(--gray-9)",
            ),
            spacing="2",
            align_items="center",
            width="100%",
        ),
        rx.cond(
            AdvisorState.relatorio_chart_data_mes.length() > 0,
            rx.fragment(
                _grafico_rosca_categorias_mes(),
                rx.vstack(
                    rx.foreach(AdvisorState.relatorio_category_list_mes, _categoria_row),
                    spacing="2",
                    width="100%",
                ),
            ),
            rx.text(
                "Nenhuma saída registrada neste mês.",
                size="2",
                color="var(--gray-9)",
                padding_y="1em",
                text_align="center",
            ),
        ),
    )


def relatorios_panel() -> rx.Component:
    """Conteúdo da aba Relatórios: entradas x saídas (6 meses), distribuição
    por categoria e um card de insight em linguagem natural.

    Ao clicar em um mês no gráfico de barras, o donut de categorias abaixo
    é filtrado para mostrar apenas as categorias daquele mês, com um título
    indicando qual mês está sendo observado."""
    return rx.box(
        rx.cond(
            AdvisorState.transacoes_todas.length() > 0,
            rx.vstack(
                rx.hstack(
                    rx.heading("Relatórios", size="4", color="#1a2540"),
                    rx.spacer(),
                    rx.button(
                        rx.icon("download", size=16),
                        "Exportar",
                        on_click=AdvisorState.exportar_relatorio_csv,
                        variant="soft",
                        size="2",
                        cursor="pointer",
                    ),
                    width="100%",
                    align_items="center",
                ),
                _insight_card(),
                _card(
                    rx.hstack(
                        rx.text("Entradas x Saídas · últimos 6 meses", size="3", weight="bold", color="#1a2540"),
                        rx.spacer(),
                        rx.cond(
                            AdvisorState.relatorio_mes_selecionado != "",
                            rx.text(
                                "Clique no mesmo mês para limpar",
                                size="1",
                                color="var(--gray-8)",
                                font_style="italic",
                            ),
                            rx.text(
                                "Clique em um mês para filtrar",
                                size="1",
                                color="var(--gray-8)",
                                font_style="italic",
                            ),
                        ),
                        width="100%",
                        align_items="center",
                    ),
                    _grafico_barras_mensal(),
                ),
                rx.cond(
                    AdvisorState.relatorio_mes_selecionado != "",
                    _categorias_mes_card(),
                    rx.cond(AdvisorState.chart_data.length() > 0, _categorias_card(), rx.fragment()),
                ),
                width="100%",
                spacing="3",
                padding_bottom="2em",
            ),
            _relatorios_vazio(),
        ),
        flex="1",
        min_height="0",
        width="100%",
        overflow_y="auto",
        padding_right="0.25em",
    )


def _tab_trigger(icone: str, label: str, valor: str, apenas_mobile: bool = False) -> rx.Component:
    """Botão de aba com ícone + rótulo — funciona tanto como aba comum no
    desktop quanto como item da barra de navegação inferior no celular
    (é a mesma `rx.tabs.list` que muda de posição via CSS responsivo, ver
    `right_panel`).

    `apenas_mobile=True` esconde o próprio botão (não só o conteúdo da aba)
    a partir do desktop — usado pela aba "Dashboard", que no desktop já
    aparece fixa na coluna da esquerda (ver `dashboard_panel`/`pages.py`),
    então o botão duplicado só confundia (clicar nele mostrava uma área
    vazia, já que o conteúdo dessa aba também só existe no celular)."""
    extra = {"display": ["flex", "flex", "none"]} if apenas_mobile else {}
    return rx.tabs.trigger(
        rx.vstack(
            rx.icon(icone, size=19),
            rx.text(label, size="1"),
            spacing="1",
            align_items="center",
        ),
        value=valor,
        style={
            "display": "flex",
            "flex_direction": "column",
            "align_items": "center",
            "padding": "0.35em 0.9em",
            "border_radius": "14px",
            "color": "var(--gray-9)",
            "cursor": "pointer",
            "&[data-state='active']": {
                "color": COR_NAVY,
                "background_color": COR_NAVY_SUAVE,
                "font_weight": "700",
            },
        },
        **extra,
    )


def right_panel() -> rx.Component:
    """Painel principal: abas Dashboard* / Chat / Transações / Relatórios.

    *A aba "Dashboard" só existe (e só aparece na barra) no celular — no
    desktop a visão geral já é exibida fixa na coluna esquerda, então a
    aba fica escondida pra não duplicar. No celular a `rx.tabs.list` some
    do topo e passa a flutuar fixa no rodapé da tela (barra de navegação),
    só trocando alguns estilos via arrays de breakpoint — sem nenhum
    componente nem estado extra."""
    return rx.tabs.root(
        rx.tabs.list(
            _tab_trigger("layout-dashboard", "Dashboard", "dashboard", apenas_mobile=True),
            _tab_trigger("message-circle", "Chat", "chat"),
            _tab_trigger("list", "Transações", "transacoes"),
            _tab_trigger("bar-chart-3", "Relatórios", "relatorios"),
            position=["fixed", "fixed", "static"],
            bottom=["0", "0", "auto"],
            left=["0", "0", "auto"],
            width=["100%", "100%", "auto"],
            background_color=["white", "white", "transparent"],
            box_shadow=["0 -2px 14px rgba(15,32,72,0.12)", "0 -2px 14px rgba(15,32,72,0.12)", "none"],
            padding=["0.4em 0.5em", "0.4em 0.5em", "0"],
            justify_content=["space-around", "space-around", "flex-start"],
            z_index="30",
            gap=["0", "0", "0.5em"],
            flex_shrink="0",
        ),
        rx.tabs.content(
            dashboard_panel(),
            value="dashboard",
            width="100%",
            flex="1",
            min_height="0",
            display=["flex", "flex", "none"],
            padding_top="0.75em",
        ),
        rx.tabs.content(
            chat_panel(),
            value="chat",
            width="100%",
            flex="1",
            min_height="0",
            display="flex",
            padding_top="0.75em",
        ),
        rx.tabs.content(
            transacoes_panel(),
            value="transacoes",
            width="100%",
            flex="1",
            min_height="0",
            display="flex",
            padding_top="0.75em",
        ),
        rx.tabs.content(
            relatorios_panel(),
            value="relatorios",
            width="100%",
            flex="1",
            min_height="0",
            display="flex",
            padding_top="0.75em",
        ),
        default_value="chat",
        width=["100%", "100%", "60%"],
        height="100%",
        display="flex",
        flex_direction="column",
    )


# --- Modo de uso: onboarding + lista de clientes (Fase 7) ---


def _onboarding_card(
    titulo: str,
    descricao: str,
    chips: list,
    on_click,
    recomendado: bool = False,
) -> rx.Component:
    """Um dos dois cards da tela de escolha de modo (Pessoal / Assessor
    Financeiro multiempresa) — `titulo`, `descricao` e `chips` são sempre
    texto fixo (não vêm do estado), então usar Python puro aqui é seguro."""
    return rx.vstack(
        rx.cond(
            recomendado,
            rx.box(
                rx.text("Recomendado", size="1", weight="bold", color="white"),
                background_color=COR_NAVY,
                padding="0.2em 0.7em",
                border_radius="999px",
            ),
            rx.fragment(),
        ),
        rx.heading(titulo, size="5", color="#1a2540"),
        rx.text(descricao, size="2", color="var(--gray-9)"),
        rx.hstack(
            *[
                rx.box(
                    rx.text(chip, size="1", color="var(--gray-10)"),
                    background_color="var(--gray-3)",
                    padding="0.2em 0.6em",
                    border_radius="999px",
                )
                for chip in chips
            ],
            spacing="2",
            flex_wrap="wrap",
        ),
        rx.button(
            "Continuar",
            on_click=on_click,
            background_color=COR_NAVY,
            color="white",
            size="3",
            width="100%",
            cursor="pointer",
            margin_top="0.5em",
            _hover={"opacity": "0.9"},
        ),
        spacing="3",
        align_items="start",
        background_color="white",
        border_radius=RAIO_CARD,
        box_shadow=SOMBRA_CARD,
        padding="1.5em",
        width="100%",
        max_width="420px",
        border=f"2px solid {COR_NAVY}" if recomendado else "1px solid #e7e9f5",
    )


def onboarding_screen() -> rx.Component:
    """Tela de escolha de modo — primeira coisa que aparece quando ainda não
    se escolheu Pessoal ou Assessor Financeiro multiempresa (referência:
    página 3 do mockup). Dá pra trocar depois a qualquer momento (botão
    'Clientes'/'Trocar de modo' no header/lista de clientes)."""
    return rx.vstack(
        rx.box(
            rx.text("💰", font_size="1.4em"),
            width="52px",
            height="52px",
            border_radius="16px",
            background_color=COR_NAVY,
            display="flex",
            align_items="center",
            justify_content="center",
        ),
        rx.text(AdvisorState.saudacao, size="5", weight="bold", color=COR_NAVY, text_align="center"),
        rx.heading("Como você quer usar a vivIA?", size="6", color="#1a2540", text_align="center"),
        rx.text(
            "Escolha o modo de assessoria. Dá pra trocar depois.",
            size="2",
            color="var(--gray-9)",
            text_align="center",
        ),
        rx.vstack(
            _onboarding_card(
                "Assessor Financeiro Pessoal",
                "Controle o seu dia a dia: saldo, gastos por categoria e "
                "transações, com lançamentos por texto no chat.",
                ["Uso individual"],
                AdvisorState.escolher_modo(MODO_PESSOAL),
                recomendado=True,
            ),
            _onboarding_card(
                "Assessor Financeiro",
                "Análises gerais: várias empresas, carteiras ou clientes "
                "diferentes, cada um com seu próprio histórico.",
                ["Multiempresa", "Múltiplos clientes"],
                AdvisorState.escolher_modo(MODO_MULTIEMPRESA),
            ),
            spacing="4",
            width="100%",
            align_items="center",
            padding_top="1em",
        ),
        spacing="3",
        align_items="center",
        width="100%",
        max_width="480px",
        padding="2em 1.5em",
    )


def _cliente_row(cliente: dict) -> rx.Component:
    """Uma linha clicável da lista de clientes — entra no espaço daquele
    cliente (chat/transações/relatórios próprios)."""
    return rx.hstack(
        rx.box(
            rx.icon("building-2", size=18, color="white"),
            width="36px",
            height="36px",
            border_radius="50%",
            background_color=COR_NAVY,
            display="flex",
            align_items="center",
            justify_content="center",
            flex_shrink="0",
        ),
        rx.text(cliente["nome"], size="3", weight="medium", color="#1a2540"),
        rx.spacer(),
        rx.icon("chevron-right", size=18, color="var(--gray-8)"),
        on_click=AdvisorState.selecionar_cliente(cliente["session_id"]),
        width="100%",
        align_items="center",
        padding="0.75em 1em",
        border_radius="14px",
        cursor="pointer",
        _hover={"background_color": "var(--gray-3)"},
    )


def _novo_cliente_form() -> rx.Component:
    """Campo + botão pra cadastrar um cliente novo."""
    return rx.hstack(
        rx.input(
            value=AdvisorState.novo_cliente_nome,
            on_change=AdvisorState.set_novo_cliente_nome,
            placeholder="Nome do cliente ou empresa",
            size="3",
            width="100%",
        ),
        rx.button(
            rx.icon("plus", size=18),
            "Adicionar",
            on_click=AdvisorState.criar_cliente,
            background_color=COR_NAVY,
            color="white",
            size="3",
            cursor="pointer",
            flex_shrink="0",
        ),
        width="100%",
        spacing="2",
    )


def _clientes_vazio() -> rx.Component:
    """Estado vazio da lista de clientes — nenhum cadastrado ainda."""
    return rx.vstack(
        rx.icon("users", size=32, color="var(--gray-8)"),
        rx.text("Nenhum cliente cadastrado ainda.", color="var(--gray-9)", size="2"),
        spacing="2",
        align_items="center",
        justify="center",
        padding_y="2em",
        width="100%",
    )


def clientes_panel() -> rx.Component:
    """Tela de seleção/cadastro de clientes do modo Assessor Financeiro
    (multiempresa) — aparece antes de qualquer dashboard/chat, porque antes
    é preciso dizer QUAL cliente (cada um com seu próprio session_id, então
    os dados nunca se misturam)."""
    return rx.vstack(
        rx.hstack(
            rx.heading("Clientes", size="6", color="#1a2540"),
            rx.spacer(),
            rx.button(
                "Trocar de modo",
                on_click=AdvisorState.trocar_modo,
                variant="ghost",
                size="2",
                color=COR_NAVY,
                cursor="pointer",
            ),
            width="100%",
            align_items="center",
        ),
        _card(_novo_cliente_form()),
        _card(
            rx.cond(
                AdvisorState.clientes.length() > 0,
                rx.vstack(
                    rx.foreach(AdvisorState.clientes, _cliente_row),
                    width="100%",
                    spacing="1",
                ),
                _clientes_vazio(),
            ),
        ),
        width="100%",
        max_width="520px",
        spacing="4",
        padding="2em 1.5em",
        align_items="stretch",
    )


# --- Login e configurações (Fase 5) ---


def _auth_logo() -> rx.Component:
    return rx.box(
        rx.text("💰", font_size="1.4em"),
        width="52px",
        height="52px",
        border_radius="16px",
        background_color=COR_NAVY,
        display="flex",
        align_items="center",
        justify_content="center",
    )


def _auth_mensagens() -> rx.Component:
    """Aviso positivo (auth_info) e erro (auth_erro) das telas de login."""
    return rx.fragment(
        rx.cond(
            AdvisorState.auth_info != "",
            rx.text(AdvisorState.auth_info, size="2", color=COR_VERDE, text_align="center"),
            rx.fragment(),
        ),
        rx.cond(
            AdvisorState.auth_erro != "",
            rx.text(AdvisorState.auth_erro, size="2", color=COR_VERMELHO, text_align="center"),
            rx.fragment(),
        ),
    )


def _auth_formulario(*filhos, on_submit) -> rx.Component:
    return rx.form(
        rx.vstack(
            _auth_logo(),
            *filhos,
            spacing="3",
            align_items="center",
            width="100%",
        ),
        on_submit=on_submit,
        reset_on_submit=False,
        width="100%",
        max_width="400px",
        padding="2em 1.5em",
    )


def _auth_titulo(titulo, subtitulo) -> rx.Component:
    return rx.fragment(
        rx.heading(titulo, size="6", color="#1a2540", text_align="center"),
        rx.text(subtitulo, size="2", color="var(--gray-9)", text_align="center"),
    )


def _form_entrar_ou_criar() -> rx.Component:
    """Login ou criação de conta (e-mail + senha)."""
    criando = AdvisorState.auth_modo == "criar"
    return _auth_formulario(
        _auth_titulo(
            rx.cond(criando, "Criar sua conta", "Entrar na vivIA"),
            rx.cond(
                criando,
                "Informe seu nome, um e-mail e uma senha de pelo menos 8 caracteres.",
                "Seus dados e suas chaves de API ficam ligados à sua conta.",
            ),
        ),
        rx.cond(
            criando,
            rx.input(
                placeholder="Nome completo",
                value=AdvisorState.auth_nome,
                on_change=AdvisorState.set_auth_nome,
                size="3",
                width="100%",
            ),
            rx.fragment(),
        ),
        rx.input(
            placeholder="E-mail",
            type="email",
            value=AdvisorState.auth_email,
            on_change=AdvisorState.set_auth_email,
            size="3",
            width="100%",
        ),
        rx.input(
            placeholder="Senha",
            type="password",
            value=AdvisorState.auth_senha,
            on_change=AdvisorState.set_auth_senha,
            size="3",
            width="100%",
        ),
        _auth_mensagens(),
        rx.button(
            rx.cond(criando, "Criar conta", "Entrar"),
            type="submit",
            size="3",
            width="100%",
        ),
        rx.cond(
            criando,
            rx.fragment(),
            rx.button(
                "Esqueci minha senha",
                type="button",
                on_click=AdvisorState.ir_para_esqueci_senha,
                variant="ghost",
                size="2",
            ),
        ),
        rx.button(
            rx.cond(
                criando,
                "Já tenho conta — entrar",
                "Ainda não tenho conta — criar",
            ),
            type="button",
            on_click=AdvisorState.alternar_auth_modo,
            variant="ghost",
            size="2",
        ),
        on_submit=lambda _dados: AdvisorState.enviar_auth(),
    )


def _form_esqueci_senha() -> rx.Component:
    """Passo 1 da recuperação: informar o e-mail para receber o código."""
    return _auth_formulario(
        _auth_titulo(
            "Recuperar senha",
            "Informe o e-mail da sua conta. Enviaremos um código para você criar uma senha nova.",
        ),
        rx.input(
            placeholder="E-mail",
            type="email",
            value=AdvisorState.auth_email,
            on_change=AdvisorState.set_auth_email,
            size="3",
            width="100%",
        ),
        _auth_mensagens(),
        rx.button("Enviar código", type="submit", size="3", width="100%"),
        rx.button(
            "Já tenho um código",
            type="button",
            on_click=AdvisorState.ir_para_codigo_recebido,
            variant="soft",
            size="2",
        ),
        rx.button(
            "Voltar para o login",
            type="button",
            on_click=AdvisorState.voltar_para_login,
            variant="ghost",
            size="2",
        ),
        on_submit=lambda _dados: AdvisorState.enviar_codigo_redefinicao(),
    )


def _form_redefinir_senha() -> rx.Component:
    """Passo 2 da recuperação: código recebido por e-mail + senha nova."""
    return _auth_formulario(
        _auth_titulo(
            "Criar nova senha",
            "Digite o código que chegou no seu e-mail e escolha uma senha nova "
            "(mínimo de 8 caracteres).",
        ),
        rx.input(
            placeholder="E-mail",
            type="email",
            value=AdvisorState.auth_email,
            on_change=AdvisorState.set_auth_email,
            size="3",
            width="100%",
        ),
        rx.input(
            placeholder="Código (ex.: ABCD-2345)",
            value=AdvisorState.auth_codigo,
            on_change=AdvisorState.set_auth_codigo,
            size="3",
            width="100%",
            auto_complete=False,
        ),
        rx.input(
            placeholder="Nova senha",
            type="password",
            value=AdvisorState.auth_senha_nova,
            on_change=AdvisorState.set_auth_senha_nova,
            size="3",
            width="100%",
        ),
        _auth_mensagens(),
        rx.button("Salvar nova senha", type="submit", size="3", width="100%"),
        rx.button(
            "Voltar para o login",
            type="button",
            on_click=AdvisorState.voltar_para_login,
            variant="ghost",
            size="2",
        ),
        on_submit=lambda _dados: AdvisorState.confirmar_redefinicao(),
    )


def auth_screen() -> rx.Component:
    """Tela de entrada: login, criação de conta ou recuperação de senha."""
    return rx.cond(
        AdvisorState.auth_modo == "esqueci",
        _form_esqueci_senha(),
        rx.cond(
            AdvisorState.auth_modo == "redefinir",
            _form_redefinir_senha(),
            _form_entrar_ou_criar(),
        ),
    )


def _ajuda_provedor(item: dict) -> rx.Component:
    """Ícone ⓘ: ao passar o mouse mostra o que é o provedor e como criar a chave."""
    return rx.hover_card.root(
        rx.hover_card.trigger(
            rx.icon(
                "info",
                size=15,
                color="var(--gray-9)",
                cursor="help",
                aria_label="Como obter esta chave",
            ),
        ),
        rx.hover_card.content(
            rx.vstack(
                rx.text(item["nome"], weight="bold", size="2", color="#1a2540"),
                rx.text(item["ajuda"], size="2", color="var(--gray-11)"),
                rx.text(
                    "Crie uma conta no site do provedor, gere a chave e cole aqui.",
                    size="1",
                    color="var(--gray-9)",
                ),
                rx.link(
                    rx.hstack(
                        rx.text("Obter chave em ", item["site"], size="2"),
                        rx.icon("external-link", size=13),
                        spacing="1",
                        align_items="center",
                    ),
                    href=item["url"],
                    is_external=True,
                ),
                spacing="2",
                max_width="280px",
            ),
            side="top",
        ),
        open_delay=150,
    )


def _chave_row(item: dict) -> rx.Component:
    """Uma linha da tela de Configurações: um provedor, com a chave
    mascarada (se já cadastrada) e o campo pra colar uma nova."""
    provedor = item["provedor"]
    return rx.vstack(
        rx.hstack(
            rx.text(item["nome"], weight="bold", size="2", color="#1a2540"),
            _ajuda_provedor(item),
            rx.spacer(),
            rx.cond(
                item["salva"] == "sim",
                rx.hstack(
                    rx.badge(item["mascara"], color_scheme="green"),
                    rx.icon_button(
                        rx.icon("trash-2", size=14),
                        on_click=AdvisorState.remover_chave_provedor(provedor),
                        variant="ghost",
                        size="1",
                        color_scheme="red",
                        aria_label="Remover chave",
                    ),
                    spacing="2",
                    align_items="center",
                ),
                rx.badge("não cadastrada", color_scheme="gray"),
            ),
            width="100%",
            align_items="center",
        ),
        rx.hstack(
            rx.input(
                placeholder="Cole aqui a chave (substitui a atual)",
                type="password",
                on_change=lambda valor: AdvisorState.set_nova_chave(provedor, valor),
                size="2",
                flex="1",
            ),
            rx.button(
                "Salvar",
                on_click=AdvisorState.salvar_chave_provedor(provedor),
                size="2",
            ),
            width="100%",
            spacing="2",
        ),
        rx.link(
            rx.hstack(
                rx.text("Como obter esta chave", size="1"),
                rx.icon("external-link", size=11),
                spacing="1",
                align_items="center",
            ),
            href=item["url"],
            is_external=True,
            color="var(--gray-10)",
        ),
        width="100%",
        spacing="2",
        padding="0.75em",
        border="1px solid #e7e9f5",
        border_radius="12px",
    )


def _nome_conta_secao() -> rx.Component:
    """Bloco 'Seu nome' das Configurações (usado na saudação)."""
    return rx.form(
        rx.vstack(
            rx.text("Seu nome", weight="bold", size="2", color="#1a2540"),
            rx.hstack(
                rx.input(
                    placeholder="Nome completo",
                    value=AdvisorState.cfg_nome,
                    on_change=AdvisorState.set_cfg_nome,
                    size="2",
                    flex="1",
                ),
                rx.button("Salvar", type="submit", size="2"),
                width="100%",
                spacing="2",
            ),
            rx.cond(
                AdvisorState.cfg_nome_msg != "",
                rx.text(
                    AdvisorState.cfg_nome_msg,
                    size="2",
                    color=rx.cond(AdvisorState.cfg_nome_ok, COR_VERDE, COR_VERMELHO),
                ),
                rx.fragment(),
            ),
            spacing="2",
            align_items="start",
            width="100%",
        ),
        on_submit=lambda _dados: AdvisorState.salvar_nome_conta(),
        reset_on_submit=False,
        width="100%",
        padding="0.75em",
        border="1px solid #e7e9f5",
        border_radius="12px",
    )


def _alterar_senha_secao() -> rx.Component:
    """Bloco 'Alterar senha' da tela de Configurações."""
    return rx.form(
        rx.vstack(
            rx.text("Alterar senha", weight="bold", size="2", color="#1a2540"),
            rx.input(
                placeholder="Senha atual",
                type="password",
                value=AdvisorState.cfg_senha_atual,
                on_change=AdvisorState.set_cfg_senha_atual,
                size="2",
                width="100%",
            ),
            rx.input(
                placeholder="Nova senha (mínimo de 8 caracteres)",
                type="password",
                value=AdvisorState.cfg_senha_nova,
                on_change=AdvisorState.set_cfg_senha_nova,
                size="2",
                width="100%",
            ),
            rx.cond(
                AdvisorState.cfg_senha_msg != "",
                rx.text(
                    AdvisorState.cfg_senha_msg,
                    size="2",
                    color=rx.cond(AdvisorState.cfg_senha_ok, COR_VERDE, COR_VERMELHO),
                ),
                rx.fragment(),
            ),
            rx.button("Alterar senha", type="submit", size="2"),
            spacing="2",
            align_items="start",
            width="100%",
        ),
        on_submit=lambda _dados: AdvisorState.alterar_senha_conta(),
        reset_on_submit=False,
        width="100%",
        padding="0.75em",
        border="1px solid #e7e9f5",
        border_radius="12px",
    )


def config_dialog() -> rx.Component:
    """Janela de Configurações: conta e chaves de API do usuário logado."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Configurações"),
            rx.dialog.description(
                rx.text("Conta: ", AdvisorState.usuario_email, size="2"),
            ),
            rx.vstack(
                rx.text(
                    "Suas chaves de API (cada provedor é opcional, mas você "
                    "precisa de pelo menos uma). Elas ficam criptografadas e "
                    "só são usadas nas suas conversas.",
                    size="2",
                    color="var(--gray-9)",
                ),
                rx.foreach(AdvisorState.chaves_ui, _chave_row),
                rx.cond(
                    AdvisorState.config_msg != "",
                    rx.text(AdvisorState.config_msg, size="2", color="var(--gray-11)"),
                    rx.fragment(),
                ),
                _nome_conta_secao(),
                _alterar_senha_secao(),
                spacing="3",
                width="100%",
                margin_top="1em",
            ),
            rx.flex(
                rx.dialog.close(
                    rx.button("Fechar", variant="soft", on_click=AdvisorState.fechar_config)
                ),
                justify="end",
                margin_top="1em",
            ),
            max_width="520px",
            max_height="90vh",
            overflow_y="auto",
        ),
        open=AdvisorState.mostrar_config,
        on_open_change=AdvisorState.set_config_aberta,
    )
