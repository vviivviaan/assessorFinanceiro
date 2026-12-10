# Publicar o vivIA gratuitamente (Render + Neon)

O vivIA (Reflex) precisa de um servidor sempre ligado, que guarda o estado de cada usuário
em memória e fala por WebSocket. Por isso usamos:

- **Render** (Web Service gratuito, via `Dockerfile`) para rodar o app;
- **Neon** (PostgreSQL gratuito) para guardar usuários, chats e transações.

O Postgres gratuito do Render expira em 30 dias, por isso o banco fica no Neon.
O SQLite (`reflex.db`) é só para uso local: no Render o disco é apagado a cada deploy.

> Confira os limites atuais dos planos gratuitos nos sites dos provedores antes de começar.
> **Não informe cartão de crédito.** Se alguma tela pedir cartão, pare.

## Variáveis de ambiente

| Variável | Valor | Para quê |
|---|---|---|
| `DATABASE_URL` | connection string do Neon | guarda os dados |
| `VIVIA_SECRET_KEY` | chave gerada pelo comando abaixo | criptografa as chaves de API dos usuários |
| `VIVIA_USAR_CHAVES_DO_ENV` | `false` | impede que visitantes usem as SUAS chaves |
| `API_URL` | `https://<nome>.onrender.com` (sem barra no final) | endereço que o navegador usa para falar com o servidor |
| `PORT` | (o Render define sozinho) | porta do servidor |
| `BREVO_API_KEY` | chave do Brevo (recomendado) | envia a confirmação de cadastro e o código do "Esqueci minha senha" para qualquer e-mail |
| `EMAIL_FROM` | remetente verificado | ex.: `vivIA <seu.email@gmail.com>` (obrigatório com o Brevo) |
| `RESEND_API_KEY` | chave do Resend (alternativa) | sem domínio próprio, só entrega para o dono da conta do Resend |

> **Não defina `DB_URL` no Render.** Ela é só para o docker compose local. Se existir,
> o app continua usando a `DATABASE_URL` (Neon), que tem prioridade, mas evite confusão.

Gere a `VIVIA_SECRET_KEY` uma vez, guarde num lugar seguro e **nunca troque**
(trocar deixa as chaves já salvas ilegíveis):

```
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

`API_URL` é lida **durante o build**: se você criar ou mudar essa variável, faça um
novo deploy (**Manual Deploy → Deploy latest commit**). Sem ela, a página abre mas não
reage (o navegador tenta falar com `localhost`).

Opcionais: `GROQ_MODEL_ID`, `OPENAI_MODEL_ID`, `GOOGLE_MODEL_ID` e `ANTHROPIC_MODEL_ID`
trocam o modelo de cada provedor sem mexer no código (útil quando um provedor desativa
um modelo antigo).

NÃO coloque `GROQ_API_KEY`/`OPENAI_API_KEY` no servidor: cada pessoa cadastra as próprias
em Configurações depois de criar a conta (Groq tem plano gratuito).

## Passo 1 — Banco no Neon

1. Crie conta em neon.com (login com GitHub/Google) e um projeto (região mais próxima, ex.: São Paulo se existir).
2. No painel, clique em **Connect** e copie a connection string
   (`postgresql://usuario:senha@ep-xxxx.../neondb?sslmode=require`).
3. Prefira a conexão **direta** (sem `-pooler` no host): as migrações do Alembic funcionam melhor.
4. Guarde essa URL: ela é a sua `DATABASE_URL`. Ela contém senha, não coloque no GitHub.

## Passo 2 — App no Render

1. Crie conta em render.com (login com GitHub).
2. **New → Web Service → Build and deploy from a Git repository** e escolha `vviivviaan/assessorFinanceiro`.
3. Configure:
   - **Language/Runtime:** Docker (ele detecta o `Dockerfile`)
   - **Branch:** `master`
   - **Instance Type:** Free
4. Em **Environment Variables**, adicione `DATABASE_URL`, `VIVIA_SECRET_KEY`,
   `VIVIA_USAR_CHAVES_DO_ENV=false` e `API_URL` (a URL `https://<nome>.onrender.com` que o
   Render mostra no topo da página do serviço).
5. **Create Web Service**. O primeiro build demora (instala dependências e compila o front).
   Ao subir, o container roda `reflex db migrate` e depois inicia o app.
6. Abra a URL `https://<nome>.onrender.com`, crie a conta e teste.

## E-mails: confirmação de cadastro e "Esqueci minha senha"

O app envia dois e-mails: a **confirmação de cadastro** (ao criar a conta) e o **código do
"Esqueci minha senha"**. Para isso o servidor precisa de um serviço de e-mail. O recomendado é o
**Brevo** (gratuito, 300 e-mails por dia, entrega para qualquer pessoa sem domínio próprio):

1. Crie uma conta gratuita em **brevo.com**.
2. Em **Senders, Domains & Dedicated IPs → Senders → Add a sender**, cadastre o e-mail que vai
   aparecer como remetente (pode ser o seu Gmail) e clique no link de confirmação que chega nele.
3. Em **SMTP & API → API Keys → Generate a new API key**, crie a chave (começa com `xkeysib-`).
4. No Render, adicione `BREVO_API_KEY` (a chave) e `EMAIL_FROM` (ex.: `vivIA <seu.email@gmail.com>`,
   com o mesmo e-mail verificado no passo 2) e salve (o Render refaz o deploy).
5. Se ainda houver `RESEND_API_KEY`, pode apagá-la: com o Brevo configurado, ele tem prioridade.

Remetente Gmail sem domínio próprio pode cair no spam ou em "Promoções" no começo; com um domínio
verificado no Brevo a entrega melhora. O Render gratuito **bloqueia SMTP**, por isso usamos a API
(HTTPS). Localmente também dá para usar SMTP: `SMTP_HOST`, `SMTP_PORT` (587), `SMTP_USER`,
`SMTP_PASSWORD` (no Gmail, uma "senha de app") e `EMAIL_FROM`.

Sem nada disso o app funciona normalmente: a conta é criada sem e-mail de confirmação e a tela de
recuperação avisa que o e-mail não está configurado. O código tem 8 caracteres, vale de 15 a 30 minutos, só funciona uma vez e
encerra os logins antigos da conta.

## Evitar a tela "Welcome to Render" (manter o app acordado)

O plano gratuito desliga o serviço após **15 minutos sem acesso**; o próximo acesso mostra a tela
"Welcome to Render / Service waking up" e demora cerca de 1 minuto. Um acesso automático a cada
10 minutos evita isso. Um serviço ligado o mês todo usa ~744 das **750 horas gratuitas** mensais,
então mantenha **só este serviço** acordado na conta.

- **Automático, já no repositório:** `.github/workflows/manter-acordado.yml` acessa
  `https://assessorfinanceiro.onrender.com/healthz` a cada 10 minutos pelo GitHub Actions (aba
  **Actions** do repositório; se aparecer um botão para habilitar workflows, habilite). O GitHub
  às vezes atrasa execuções agendadas e pausa agendamentos de repositórios sem commits há 60 dias.
- **Reforço recomendado (5 minutos de configuração):** em **cron-job.org** (gratuito), crie um
  cron job para `https://assessorfinanceiro.onrender.com/healthz` a cada **10 minutos**.

Se mudar o endereço do app, atualize a URL no cron-job.org e defina a variável `APP_URL` em
**Settings → Secrets and variables → Actions → Variables** do repositório.

## O que esperar do plano gratuito

- Sem o "manter acordado" acima, o serviço **dorme após ~15 min sem acesso** e o primeiro acesso
  depois disso demora cerca de 1 minuto.
- Memória limitada (512 MB): serve para poucos testadores ao mesmo tempo.
- Se a página abrir mas não reagir, confira primeiro a `API_URL` (acima) e refaça o deploy;
  se continuar, veja os logs do Render.

## Antes de divulgar

- Teste o fluxo completo com uma conta nova (cadastro, chave, chat, extrato).
- O limite de tentativas de login fica na memória: use **uma instância só**.
- E-mails (confirmação e "Esqueci minha senha") só funcionam com o Brevo configurado (seção acima).
- Os dados financeiros ficam no seu banco: avise os testadores e peça dados fictícios.
