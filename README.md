# Company Ops Bot

Sistema interno de operações para uma equipa remota, com o Discord como interface principal e Django como núcleo da aplicação.

O objetivo é melhorar a comunicação, dar visibilidade ao progresso e reduzir cobranças manuais — sem transformar o sistema numa ferramenta invasiva de vigilância.

## Objetivos do MVP

1. Registar membros da organização e associá-los a utilizadores do Discord.
2. Enviar DMs de daily num horário configurável.
3. Recolher, validar e guardar respostas de daily.
4. Publicar resumos no canal de relatórios.
5. Registar bloqueios e notificar os responsáveis.
6. Gerir anúncios públicos e privados.
7. Registar auditoria das ações administrativas.
8. Preparar a arquitetura para integrar GitHub e, opcionalmente, Clockify.

## Princípios

- Django é o núcleo da aplicação.
- PostgreSQL é a fonte de verdade.
- Discord é uma interface, não a base de dados.
- Integrações externas são opcionais e desacopladas.
- Não inferir falta de produtividade apenas pela ausência de commits, horas ou mensagens.
- Privacidade, transparência e permissões são requisitos funcionais.
- Começar como monólito modular; não criar microserviços prematuramente.

## Stack inicial

- Python: versão estável suportada pelas versões escolhidas das dependências.
- Django: versão estável suportada no início do projeto.
- PostgreSQL.
- `discord.py` para o bot.
- `httpx` para integrações HTTP.
- `pytest` e `pytest-django` para testes.
- Ruff para lint/format.
- Docker Compose para desenvolvimento local.
- Scheduler/worker separado para tarefas agendadas. A escolha concreta deve ser documentada em `TOOLS.md`.

## Documentos

- [`ARCHITECTURE.md`](docs/ARCHITECTURE.md): arquitetura e limites dos módulos.
- [`TOOLS.md`](docs/TOOLS.md): stack, dependências e decisões técnicas.
- [`MODELS.md`](docs/MODELS.md): entidades e relações de dados.
- [`WORKFLOWS.md`](docs/WORKFLOWS.md): fluxos funcionais do Discord.
- [`SECURITY.md`](docs/SECURITY.md): segurança, privacidade e permissões.
- [`ROADMAP.md`](docs/ROADMAP.md): fases de implementação e critérios de conclusão.
- [`DECISIONS.md`](docs/DECISIONS.md): decisões arquiteturais e questões em aberto.
- [`CLAUDE.md`](docs/CLAUDE.md): instruções para o agente de desenvolvimento.

## Iniciar o desenvolvimento

Antes de implementar funcionalidades:

1. Ler todos os documentos desta pasta.
2. Confirmar versões atuais e compatibilidade das dependências.
3. Criar a estrutura Django e configuração por ambiente.
4. Implementar primeiro o MVP descrito em `ROADMAP.md`.
5. Criar testes para regras de negócio e permissões antes de avançar para integrações.
6. Nunca colocar tokens ou segredos no repositório.

## Execução local

```bash
make setup        # uv sync + cria .env a partir de .env.example (defina DJANGO_SECRET_KEY)
make db           # PostgreSQL + Redis via Docker Compose
make migrate
make test         # pytest (usa PostgreSQL)
make lint
make run          # HTTP: /dashboard/ (login e gestão), /health/ (o /admin/ é só fallback técnico)
make bot          # processo dedicado do bot Discord
make worker       # worker Celery (executa os envios)
make beat         # Celery beat (um único processo; dispara o tick por minuto)
```

Requisitos: Python 3.13+, [uv](https://docs.astral.sh/uv/), Docker. O bot e o worker exigem
`DISCORD_BOT_TOKEN`, `DISCORD_GUILD_ID` e `DISCORD_REPORTS_CHANNEL_ID`; o resto corre sem eles.
Nunca corra bot/worker/beat dentro dos workers HTTP e mantenha **uma só instância** do beat.

Fluxo do daily: o beat dispara `tick` a cada minuto → quando um passo vence (prompt às `send_time`,
lembretes a cada `reminder_interval_minutes`, no fuso da organização) cria uma task por membro →
o worker envia a DM (idempotente por membro/data, retry com backoff) → o botão abre um modal no bot →
`submit_daily` guarda no PostgreSQL → `DailyReportSubmitted` enfileira a publicação no canal de
relatórios. Falhas de publicação não perdem a submissão; reprocessar com
`python manage.py reprocess_deliveries`.

O projeto não deve assumir um número fixo de developers, horários ou nomes de canais. Esses dados devem ser configuráveis.
