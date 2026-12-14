# Tools e dependências

## Stack recomendada

| Área | Escolha inicial | Observações |
|---|---|---|
| Linguagem | Python | Usar type hints e configuração reproduzível |
| Web/backend | Django | Núcleo da aplicação e painel administrativo |
| Base de dados | PostgreSQL | Fonte de verdade |
| Discord | `discord.py` | Bot, slash commands, DMs, modals e buttons |
| HTTP client | `httpx` | Integrações externas |
| Configuração | `django-environ` ou `pydantic-settings` | Escolher uma opção, evitar duplicação |
| Testes | `pytest`, `pytest-django` | Unitários e integração |
| Lint/format | Ruff | Automatizar no CI |
| Containers | Docker Compose | Ambiente local reproduzível |
| Agendamento | APScheduler ou worker com Celery | Escolher após validar o desenho de execução |
| Filas (quando necessário) | Celery + Redis | Não obrigatório no primeiro commit |
| CI | GitHub Actions | Testes, lint e verificações |
| Erros | Sentry ou logging estruturado | Sentry é opcional; não é requisito do MVP |

## Decisão sobre scheduler

Escolher uma única abordagem inicial e documentar a decisão em `DECISIONS.md`.

### Opção A — APScheduler
Adequado para um sistema pequeno com um processo scheduler dedicado. Não executar o mesmo scheduler em cada worker web. Confirmar a estratégia de persistência e coordenação antes de produção.

### Opção B — Celery + Redis
Mais adequado quando forem necessárias filas duráveis, retries, múltiplos workers e tarefas com volume crescente. Tem mais infraestrutura e configuração.

Não usar `asyncio.create_task()` ou timers em memória como mecanismo de agendamento durável.

## Versões

Não fixar versões inventadas neste documento. Ao iniciar:
1. Verificar as versões estáveis e compatíveis de Python, Django e `discord.py`.
2. Fixar versões no ficheiro de dependências/lockfile.
3. Registar a versão de Python usada em desenvolvimento e produção.
4. Atualizar dependências com testes.

## Desenvolvimento local

O agente deve criar:
- `pyproject.toml` ou ficheiro de dependências consistente.
- `.env.example` com nomes de variáveis, sem segredos.
- `compose.yaml` para PostgreSQL e serviços necessários.
- `Makefile` ou comandos documentados para setup, testes, lint e migrações.
- Configuração de logging.
- CI mínimo.

## Variáveis de ambiente esperadas

Exemplo conceptual; o nome final pode variar:

```dotenv
DJANGO_SECRET_KEY=
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgresql://user:password@db:5432/company_ops
DISCORD_BOT_TOKEN=
DISCORD_GUILD_ID=
DISCORD_REPORTS_CHANNEL_ID=
DISCORD_ANNOUNCEMENTS_CHANNEL_ID=
ORGANIZATION_TIMEZONE=Africa/Luanda
GITHUB_WEBHOOK_SECRET=
GITHUB_TOKEN=
CLOCKIFY_API_KEY=
CLOCKIFY_WORKSPACE_ID=
```

Não exigir variáveis de GitHub ou Clockify para iniciar o MVP. As integrações opcionais devem ser desativadas se não tiverem configuração.

## Regras para segredos

- `.env` fica fora do Git.
- Nunca colocar tokens em código, fixtures, testes, screenshots ou logs.
- Usar tokens com o menor conjunto de permissões necessário.
- Rotacionar imediatamente um segredo que tenha sido exposto.
