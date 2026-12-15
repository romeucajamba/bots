# Company Ops

Sistema interno de operações para equipas remotas, desenvolvido como um **monólito modular em Django** com **PostgreSQL** como fonte de verdade, **Discord** como interface principal da equipa e **Celery + Redis** para agendamento e processamento assíncrono resiliente.

---

## 1. Sobre o Projeto

### O que é?
O **Company Ops** é uma plataforma interna para coordenar o ritmo operacional diário de equipas de engenharia sem transformar o acompanhamento em vigilância invasiva. Centraliza registos de *dailys*, visibilidade de bloqueios, estrutura organizacional (membros, equipas e projetos) e auditoria administrativa num único núcleo Django, enquanto a equipa interage diretamente no Discord onde já trabalha.

### O que faz?
- **Gestão organizacional pelo Dashboard (`/dashboard/`)**: gestão de membros (associados ao Discord ID), equipas, projetos e parâmetros do *daily*, sem depender do `/admin/` no fluxo diário.
- **Envio automático e idempotente de *dailys***: dispara DMs no Discord no horário e fuso horário da organização (ex.: `Africa/Luanda`), com lembretes configuráveis apenas para quem ainda não submeteu.
- **Recolha estruturada via Discord Modal**: o membro clica no botão da DM e preenche *Trabalho realizado*, *Próximas prioridades*, *Estado de bloqueio* (`NONE`, `NEEDS_HELP`, `BLOCKED`) e *Notas para a equipa*.
- **Publicação automática em canal de relatórios**: cada *daily* submetido é guardado no PostgreSQL e enfileirado para publicação no canal configurado; falhas de publicação nunca perdem a submissão e podem ser reprocessadas.
- **Controlo de acesso por papéis e privacidade**:
  - `Developer`: consulta apenas os seus próprios *dailys* e lê equipas/projetos.
  - `Tech Lead`: consulta *dailys* da equipa, vê falhas de entrega e gere equipas/projetos.
  - `Admin` / Superuser: gere membros, definições do *daily* e consulta auditoria.
  - `CEO`: vê apenas **resumos agregados**, sem detalhes individuais privados.
- **Auditoria administrativa**: regista quem alterou quê, sem nunca guardar palavras-passe, tokens ou segredos.
- **Health check operacional (`/health/`)**: verifica a disponibilidade da aplicação e da ligação ao PostgreSQL para probes de Docker/Kubernetes.

> **Evolução planeada ([docs/ROADMAP.md](docs/ROADMAP.md)):** anúncios públicos/privados com confirmação, gestão dedicada de bloqueios, resumos semanais executivos e integrações opcionais desacopladas com **GitHub** (webhooks/PRs) e **Clockify** (opcional e não bloqueante).

### Como funciona (fluxo do Daily)?
1. O processo **`beat`** (única instância) executa `apps.dailys.tasks.tick` a cada minuto.
2. O scheduler calcula a data operacional no fuso da organização (`DailyConfig.timezone` ou `ORGANIZATION_TIMEZONE`), verifica se está na hora do prompt (`send_time`) ou de um lembrete (`reminder_interval_minutes`, até `max_reminders`) e regista um `ScheduledRun` único na BD (evita disparos duplicados mesmo após reinícios; passos com atraso > 3h são ignorados para não notificar fora de horas).
3. Para cada membro ativo e elegível sem submissão, é enfileirada uma task Celery `send_prompt`.
4. O **`worker`** cria/recupera `NotificationDelivery` (idempotente por membro/data/sequência) e envia a DM via **Discord REST API (`httpx`)**, aplicando *retry* com backoff exponencial + jitter apenas em falhas transitórias (429/5xx/timeout) e registando erros permanentes (ex.: DM fechada/403) sem repetir.
5. O membro clica em **"Preencher daily"** na DM; o processo **`bot`** (`discord.py`) abre o `DailyModal` e envia os dados validados para `submit_daily`.
6. O *daily* é persistido no **PostgreSQL** (`DailyReport`), dispara o evento `DailyReportSubmitted` e enfileira `publish_report` no Celery para publicar o resumo no canal de relatórios.

---

## 2. Como Usar e Integrar

### 2.1. Acesso ao Admin, Dashboard e URLs

A aplicação expõe **duas interfaces web** (por omissão em `http://127.0.0.1:8000` localmente, ou `https://<teu-dominio>` em produção):

- **Dashboard Operacional (`/dashboard/`)** — interface principal recomendada para gerir membros, equipas, projetos, definições do daily e acompanhar submissões.
- **Django Admin (`/admin/`)** — painel técnico administrativo (fallback para operações diretas sobre a base de dados).

#### Criar o primeiro utilizador administrador
Antes do primeiro login (numa base de dados nova), é obrigatório criar um superutilizador (que recebe automaticamente permissões completas de `Admin` no Dashboard e acesso ao `/admin/`):

**Modo automático / sem terminal interativo (recomendado para produção / PaaS):**
Define temporariamente nas variáveis de ambiente da plataforma:
```dotenv
DJANGO_SUPERUSER_USERNAME=admin
DJANGO_SUPERUSER_EMAIL=admin@tuaempresa.com
DJANGO_SUPERUSER_PASSWORD=UmaPasswordForteAqui
```
E faz deploy / sobe o container `web`. No arranque do `web`, o [docker-entrypoint.sh](docker-entrypoint.sh) executa automaticamente `python manage.py bootstrap_db`, que:
- Aguarda o PostgreSQL ficar acessível;
- Adquire um **advisory lock** no PostgreSQL (evita conflitos se várias réplicas subirem ao mesmo tempo);
- Aplica **apenas migrações pendentes** (`migrate --noinput` — cria tabelas se a BD estiver vazia ou adiciona apenas tabelas/alterações novas, sem nunca apagar tabelas nem sobrescrever dados existentes);
- Executa `ensure_superuser` de forma idempotente (cria o admin apenas se ainda não existir, sem alterar passwords existentes nem fazer log de segredos).

> **Controlo opcional:** o comportamento padrão (`AUTO_MIGRATE=auto`) corre `bootstrap_db` automaticamente no `web` (`gunicorn`) e ignora em `bot`, `worker` e `beat`. Para desativar (ex.: se o CI/CD correr migrações num passo separado), define `AUTO_MIGRATE=false`. **Boa prática:** depois de o admin ser criado no primeiro deploy, remove `DJANGO_SUPERUSER_PASSWORD` das variáveis de ambiente da plataforma.

**Modo interativo (local ou terminal SSH/container):**
```bash
# Em Docker / Produção (com o container web a correr)
docker compose -f compose.prod.yaml --env-file .env.prod exec web python manage.py createsuperuser

# Ou em desenvolvimento local (uv / ambiente virtual)
uv run python manage.py createsuperuser
# ou: .venv/bin/python manage.py createsuperuser
```

#### Mapa de URLs disponíveis

| URL | Acesso | Para que serve |
|---|---|---|
| `/` | Público (redireciona) | Redireciona automaticamente para `/dashboard/` |
| `/dashboard/login/` | Público | Página de login do Dashboard |
| `/dashboard/` | Autenticado | Visão geral diária (submetidos, "por submeter", bloqueios e falhas de entrega) |
| `/dashboard/dailys/` | Developer / Tech Lead / Admin | Consulta de dailys por data (filtrada por papel) |
| `/dashboard/members/` | Tech Lead (leitura) / Admin (gestão) | Gestão de membros, papéis (`Developer`, `Tech Lead`, `CEO`, `Admin`) e **Discord User ID** |
| `/dashboard/teams/` | Todos (leitura) / Tech Lead e Admin (gestão) | Gestão de equipas e atribuição de membros |
| `/dashboard/projects/` | Todos (leitura) / Tech Lead e Admin (gestão) | Gestão de projetos e estado (`Ativo`, `Em pausa`, `Arquivado`) |
| `/dashboard/settings/` | Admin | Configurar horário do daily (`send_time`), fuso horário, lembretes, canal de relatórios e papéis elegíveis (sem *redeploy*) |
| `/admin/` | Superuser / Staff | Painel técnico Django Admin (fallback administrativo) |
| `/health/` | Público | Health check da aplicação e PostgreSQL (`{"status": "ok", "database": "up"}`) |

> **Nota sobre contas de membros:** ao criar membros em `/dashboard/members/`, a palavra-passe é opcional — membros sem palavra-passe interagem apenas via Discord; membros com palavra-passe podem aceder ao Dashboard conforme o seu papel.

> **Troubleshooting em produção (404 / proxy):**
> - Confirma que o reverse proxy / plataforma (Traefik, Coolify, Dokploy, Nginx, etc.) encaminha tráfego para a porta **`8000`** do container `web` (e que o serviço está a correr `gunicorn`, não `bot`/`worker`).
> - Testa primeiro `https://<teu-dominio>/health/`: deve responder `200 OK` com `{"status": "ok", "database": "up"}`.
> - Se o proxy publicar a aplicação sob um prefixo (ex.: `/ops/` ou `/api/`), ativa *StripPrefix* no proxy para que o Django receba `/dashboard/`, `/admin/` e `/health/` na raiz.
> - Garante que `DJANGO_ALLOWED_HOSTS` e `DJANGO_CSRF_TRUSTED_ORIGINS` incluem o domínio real de produção.

### 2.2. Como integrar com o Discord

O **Dashboard** e a **API/BD** funcionam mesmo sem Discord configurado. Para ativar o bot e o envio de DMs/relatórios:

1. No [Discord Developer Portal](https://discord.com/developers/applications), cria uma aplicação e adiciona um **Bot**.
2. Copia o **Bot Token** para `DISCORD_BOT_TOKEN` (nunca commitar no Git).
3. **Intents**: o `OpsBot` usa `discord.Intents.none()` (princípio do menor privilégio) — não precisa de *Privileged Intents* ativos.
4. Convida o bot para o teu servidor (*Guild*) com permissões mínimas para enviar mensagens no canal de relatórios (`Send Messages`, `View Channel`).
5. Ativa o **Modo de Programador** no cliente Discord para copiar os IDs numéricos (snowflakes):
   - `DISCORD_GUILD_ID`: ID do servidor.
   - `DISCORD_REPORTS_CHANNEL_ID`: ID do canal onde os resumos de daily serão publicados.
   - `DISCORD_ANNOUNCEMENTS_CHANNEL_ID`: ID do canal de anúncios (opcional).
   - ID de cada utilizador no Discord → preencher no perfil do membro em `/dashboard/members/`.

### 2.3. Integrações opcionais (preparadas na configuração)
As variáveis abaixo são opcionais e não impedem o arranque do sistema:
- **GitHub**: `GITHUB_WEBHOOK_SECRET`, `GITHUB_TOKEN`.
- **Clockify**: `CLOCKIFY_API_KEY`, `CLOCKIFY_WORKSPACE_ID`.

### 2.4. Variáveis de ambiente principais

Baseado em [.env.example](.env.example):

| Variável | Obrigatória | Descrição |
|---|---|---|
| `DJANGO_SECRET_KEY` | Sim | Chave criptográfica forte e única por ambiente |
| `DJANGO_DEBUG` | Não (`False`) | Sempre `False` em produção |
| `DJANGO_ALLOWED_HOSTS` | Sim (prod) | Domínios permitidos separados por vírgula (ex.: `ops.empresa.com`) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Sim (HTTPS) | Origens HTTPS confiáveis (ex.: `https://ops.empresa.com`) |
| `DJANGO_USE_HTTPS` | Não (`False`) | Em produção com TLS proxy, definir `True` (ativa HSTS e cookies `Secure`) |
| `DJANGO_SECURE_SSL_REDIRECT` | Não (`False`) | Redireciona HTTP → HTTPS (mantendo `/health/` isento) |
| `DJANGO_DB_CONN_MAX_AGE` | Não (`0`) | Tempo de reutilização de conexões PostgreSQL em segundos (ex.: `60` no `web`) |
| `DATABASE_URL` | Sim | URL PostgreSQL (`postgresql://user:pass@host:5432/db`) |
| `CELERY_BROKER_URL` | Sim | URL Redis (`redis://:pass@host:6379/0`) |
| `ORGANIZATION_TIMEZONE` | Não (`Africa/Luanda`) | Fuso horário IANA da organização |
| `DISCORD_BOT_TOKEN` | Para bot/worker | Token do bot Discord |
| `DISCORD_GUILD_ID` | Para bot | ID numérico do servidor Discord |
| `DISCORD_REPORTS_CHANNEL_ID` | Para worker | ID numérico do canal de relatórios |
| `DAILY_SEND_TIME` / `DAILY_MAX_REMINDERS` | Não (`09:00` / `2`) | Valores padrão iniciais de `DailyConfig` |

---

## 3. Como Rodar

### 3.1. Desenvolvimento local

> **Regra operacional importante:** nunca correr bot, worker ou beat dentro do processo HTTP e manter **apenas 1 instância** do Celery Beat.

```bash
# 1. Instalar dependências e criar .env a partir de .env.example
make setup
# Editar .env e definir pelo menos DJANGO_SECRET_KEY (e credenciais Discord se for testar o bot)

# 2. Subir PostgreSQL 15 e Redis 7 via Docker Compose
make db

# 3. Aplicar migrações e criar o primeiro administrador
make migrate
uv run python manage.py createsuperuser

# 4. Iniciar os processos em terminais separados
make run      # Servidor HTTP local em http://127.0.0.1:8000/dashboard/
make worker   # Worker Celery (envios de DM e publicação de relatórios)
make beat     # Scheduler Celery Beat (1 única instância)
make bot      # Bot Discord (requer DISCORD_BOT_TOKEN)
```

### 3.2. Testes, qualidade de código e comandos úteis

```bash
make test                                  # Executa toda a suíte pytest (contra PostgreSQL)
make lint                                  # Verifica lint e formatação com Ruff
make fmt                                   # Formata código e corrige regras autofix do Ruff
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py reprocess_deliveries   # Reprocessa publicações de relatórios com estado FAILED
```

### 3.3. Execução em produção (Docker)

O projeto inclui um [Dockerfile](Dockerfile) multi-stage otimizado e endurecido (não-root `UID 10001`, `/app` imutável, sem ferramentas de dev/build nem `pip`, PID 1 com `tini`, Gunicorn + WhiteNoise com ativos comprimidos/hash e `HEALTHCHECK` nativo), acompanhado de [.dockerignore](.dockerignore) *default-deny* e [compose.prod.yaml](compose.prod.yaml).

```bash
# 1. Criar .env.prod (fora do Git!) com segredos fortes:
#    DJANGO_SECRET_KEY, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, REDIS_PASSWORD,
#    DJANGO_ALLOWED_HOSTS=ops.tuaempresa.com,
#    DJANGO_CSRF_TRUSTED_ORIGINS=https://ops.tuaempresa.com,
#    DJANGO_USE_HTTPS=True, DISCORD_BOT_TOKEN, DISCORD_GUILD_ID, DISCORD_REPORTS_CHANNEL_ID

# 2. Construir a imagem de produção
docker build -t company-ops:prod .

# 3. Aplicar migrações de base de dados
docker compose -f compose.prod.yaml --env-file .env.prod run --rm migrate

# 4. Criar o primeiro utilizador administrador (apenas na primeira instalação)
docker compose -f compose.prod.yaml --env-file .env.prod run --rm migrate \
  python manage.py createsuperuser

# 5. Subir todos os serviços isolados (db, redis, web, bot, worker, beat)
docker compose -f compose.prod.yaml --env-file .env.prod up -d

# 6. Verificar estado e healthchecks
docker compose -f compose.prod.yaml --env-file .env.prod ps
```

> **TLS/HTTPS em produção:** o serviço `web` faz bind apenas em `127.0.0.1:8000`. Coloca um reverse proxy com terminação TLS (**Caddy**, **Nginx**, **Traefik** ou Load Balancer) à frente a encaminhar o header `X-Forwarded-Proto: https`. Para escalar workers HTTP sem reconstruir a imagem, usa a variável `GUNICORN_CMD_ARGS` (ex.: `--workers 4 --threads 4`).

---

## 4. Arquitetura

### Visão geral

```text
                    ┌──────────────────────────────┐
                    │   Reverse Proxy (TLS/HTTPS)  │
                    └──────────────┬───────────────┘
                                   │ HTTP :8000
                                   ▼
┌─────────────────────┐   ┌─────────────────┐   ┌──────────────────────┐
│   Discord Users     │   │  web (Gunicorn  │   │  beat (Celery Beat)  │
│  DMs / Modals / Ch. │   │  + WhiteNoise)  │   │  1 instância (60s)   │
└────┬───────────▲────┘   └────────┬────────┘   └──────────┬───────────┘
     │ Gateway   │ REST            │                       │ enfileira tick
     ▼           │ (httpx)         │                       ▼
┌─────────┐  ┌───┴────────────┐    │             ┌──────────────────────┐
│   bot   │  │ worker (Celery)│◄───┼─────────────┤  Redis 7 (Broker)    │
│discord.py  │   N instâncias │    │             │  (rede interna)      │
└────┬────┘  └───────┬────────┘    │             └──────────────────────┘
     │               │             │
     └───────────────┴──────┬──────┘
                            ▼
                ┌────────────────────────┐
                │   Django Core Domain   │
                │ Services · Permissions │
                │ State Machine · Events │
                └───────────┬────────────┘
                            ▼
                ┌────────────────────────┐
                │   PostgreSQL 15 (SoT)  │
                │   (rede interna)       │
                └────────────────────────┘
```

### Estrutura de diretórios

```text
Company-OPS/
├── config/                  # Settings, URLs, WSGI/ASGI e configuração Celery
├── apps/
│   ├── core/                # Healthcheck, EventBus, StateMachine, Retry, Timezone e comando run_discord_bot
│   ├── accounts/            # User customizado, MemberProfile, papéis e permissões centralizadas
│   ├── organization/        # Modelos Team e Project
│   ├── dailys/              # DailyConfig, DailyReport, agendamento, jobs, listeners e tasks Celery
│   ├── notifications/       # NotificationDelivery, ScheduledRun, MessageGateway e reprocess_deliveries
│   ├── integrations/discord/# OpsBot (discord.py) e DiscordRestGateway (httpx)
│   ├── dashboard/           # Views, formulários, queries, templates HTML e CSS próprio
│   └── audit/               # AuditEvent e serviço de registo de ações administrativas
├── tests/                   # Suíte pytest (unitários, permissões, idempotência, agendamento e dashboard)
├── docs/                    # Documentação técnica (ARCHITECTURE, MODELS, SECURITY, WORKFLOWS, DECISIONS, ROADMAP)
├── Dockerfile               # Build multi-stage seguro para produção
├── .dockerignore            # Política default-deny para impedir vazamento de ficheiros
├── compose.yaml             # Stack local (PostgreSQL + Redis)
├── compose.prod.yaml        # Stack de produção endurecida (read-only, cap_drop ALL, rede interna)
├── Makefile                 # Atalhos de desenvolvimento
└── pyproject.toml / uv.lock # Dependências e lockfile determinístico
```

### Padrões arquiteturais aplicados
- **Adapter (`MessageGateway`)**: desacopla o domínio do cliente Discord, permitindo testes rápidos com `FakeGateway`.
- **State Machine (`DAILY_FLOW`)**: valida transições de estado do *daily* de forma explícita.
- **Observer (`EventBus`)**: isola *listeners* (ex.: falha na publicação não reverte a gravação do *daily*).
- **Idempotência na BD**: constraints únicas em `DailyReport`, `NotificationDelivery` e `ScheduledRun`.
- **Retry com backoff + jitter**: retentativas automáticas apenas para `TransientError`; nunca para `PermanentError`.

---

## 5. Dependências, Bibliotecas e Frameworks

### Stack principal e produção ([pyproject.toml](pyproject.toml))

| Componente | Tecnologia / Biblioteca | Versão | Função |
|---|---|---|---|
| **Linguagem** | Python | `>=3.13` (`3.13.x`) | Runtime principal com `zoneinfo` nativo |
| **Gestor de pacotes** | `uv` | `0.9.x` | Resolução rápida e lockfile reproduzível (`uv.lock`) |
| **Framework Web / ORM** | `Django` | `>=5.2,<5.3` (LTS) | Núcleo de domínio, ORM, auth, dashboard e migrações |
| **Base de dados** | PostgreSQL + `psycopg[binary]` | `15` / `>=3.2` | Fonte de verdade operacional (`nulls_distinct=False`) |
| **Bot Discord** | `discord.py` | `>=2.7` | Gateway minimalista para botões e modais |
| **Cliente HTTP** | `httpx` | `>=0.28` | Envio REST para API do Discord e integrações externas |
| **Filas e Scheduler** | `celery[redis]` + Redis | `>=5.5` / `7-alpine` | Execução assíncrona, retries com backoff e tick de 1 min |
| **Configuração** | `django-environ` | `>=0.12` | Leitura tipada de variáveis de ambiente e `DATABASE_URL` |
| **Servidor WSGI (Prod)** | `gunicorn` | `>=23.0` | Servidor HTTP de produção (`gthread`) |
| **Estáticos (Prod)** | `whitenoise` | `>=6.8` | Servir CSS/estáticos comprimidos com hash e cache imutável |
| **Containerização** | Docker + `tini` | Multi-stage Debian Slim | Isolamento, PID 1, rootfs imutável e segurança em produção |

### Desenvolvimento, Testes e CI

| Ferramenta | Versão | Função |
|---|---|---|
| `pytest` + `pytest-django` | `>=8` / `>=4.9` | Testes automatizados contra PostgreSQL |
| `ruff` | `>=0.8` | Linter e formatador de código |
| GitHub Actions | [.github/workflows/ci.yml](.github/workflows/ci.yml) | CI automático: `ruff`, `makemigrations --check` e `pytest` |

---

## 6. Como Baixar para Usar

### Pré-requisitos
- **Git**
- **Docker** e **Docker Compose** (v2)
- Para desenvolvimento local fora de container: **Python 3.13+** e **[uv](https://docs.astral.sh/uv/)**

### Passo a passo para clonar e começar

```bash
# 1. Clonar o repositório
git clone https://github.com/romeucajamba/bots.git Company-OPS
cd Company-OPS

# 2. Preparar o ambiente local (instala deps e cria .env)
make setup

# 3. Configurar .env (gerar uma DJANGO_SECRET_KEY forte)
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
# Colar o valor gerado em DJANGO_SECRET_KEY no ficheiro .env

# 4. Subir PostgreSQL e Redis, migrar a BD e criar o admin
make db
make migrate
uv run python manage.py createsuperuser

# 5. Arrancar o servidor web (e, noutros terminais, worker, beat e bot)
make run
```

Se preferires baixar e correr **apenas com Docker** (sem instalar Python ou `uv` na máquina):

```bash
git clone https://github.com/romeucajamba/bots.git Company-OPS
cd Company-OPS
cp .env.example .env.prod
# Editar .env.prod com as credenciais e variáveis de ambiente desejadas
docker build -t company-ops:prod .
docker compose -f compose.prod.yaml --env-file .env.prod run --rm migrate
docker compose -f compose.prod.yaml --env-file .env.prod up -d

```

---

## Super user
 Apenas correr o comando createsuperuser --noinput no console da tua plataforma de deploy, ele lerá as variaveis de ambiente.

## Documentação Adicional

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Arquitetura detalhada e limites dos módulos
- [docs/MODELS.md](docs/MODELS.md) — Entidades e relações de dados
- [docs/WORKFLOWS.md](docs/WORKFLOWS.md) — Fluxos operacionais do Discord
- [docs/SECURITY.md](docs/SECURITY.md) — Política de segurança, privacidade e permissões
- [docs/TOOLS.md](docs/TOOLS.md) — Decisões de stack e dependências
- [docs/DECISIONS.md](docs/DECISIONS.md) — Registo de decisões arquiteturais (ADR)
- [docs/ROADMAP.md](docs/ROADMAP.md) — Fases de implementação e próximos passos
