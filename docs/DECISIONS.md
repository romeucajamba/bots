# Decisões arquiteturais

## Decidido

### Django como núcleo
O projeto será um monólito modular Django para partilhar autenticação, permissões, modelos e regras de negócio.

### Discord como interface principal
A equipa interage com o sistema através de DMs, slash commands, botões e modals. A base de dados continua a ser a fonte de verdade.

### PostgreSQL
Base de dados principal para dados operacionais e histórico.

### Clockify opcional
O sistema não deve depender de uma conta Clockify nem de um plano pago para funcionar.

### Métricas com contexto
Horas, commits e PRs são sinais, não uma pontuação automática de produtividade.

### Sem microserviços no MVP
Separar processos operacionais quando necessário, mas não distribuir o domínio por serviços independentes antes de existir uma necessidade concreta.

### Stack fixada na Fase 0
- Python 3.13, Django 5.2 LTS (série 6.x existe; LTS escolhida por estabilidade), `discord.py` 2.7, PostgreSQL 15 (mínimo exigido por `nulls_distinct` na constraint de entregas).
- ~~Scheduler: APScheduler~~ **Substituído por Celery + Redis** (decisão do utilizador, mesmo dia): APScheduler em processo único não dá filas duráveis, retries distribuídos nem escala de workers. Ver secção "Celery".
- Bot e scheduler enviam por **REST** (`httpx`) através do `MessageGateway` (Adapter); só o bot mantém ligação gateway do Discord, apenas para interações.
- App extra `notifications` (não listada em ARCHITECTURE.md) para `NotificationDelivery`, partilhado por daily, anúncios e relatórios.
- Padrões: Adapter (`MessageGateway`), State Machine (`DAILY_FLOW`), Observer (`apps/core/events.py`), Retry com backoff+jitter (`apps/core/retry.py`). Circuit Breaker adiado: volume baixo, retry limitado chega.
- Política provisória de edição do daily: editável até ser `REVIEWED` (questão 7 continua em aberto).

### Celery + Redis
- Broker Redis; PostgreSQL continua a ser a fonte de verdade (sem result backend). Redis só guarda trabalho em fila: perder o Redis não perde dailys nem estado de entregas.
- **Beat só faz `tick` a cada minuto.** Horários vêm de `DailyConfig` na BD (editáveis sem redeploy); `ScheduledRun` (único por passo/dia) garante um só fan-out, e é revertido se o broker falhar. Passos atrasados mais de 3 h são ignorados para não avisar a equipa fora de horas.
- Uma task por membro (`send_prompt`) e por publicação (`publish_report`): `autoretry_for=TransientError` com backoff exponencial + jitter, máx. 5 retries; na última tentativa a entrega fica `FAILED`. Erros permanentes (DM fechada, 403) nunca são repetidos. As tasks fazem 1 tentativa e nunca dormem dentro do worker.
- `acks_late` + `reject_on_worker_lost`: seguro porque todas as tasks são idempotentes (`NotificationDelivery`).
- Exige **um** beat e N workers. Em testes, `task_always_eager` e gateway falso; nenhum teste toca no broker.
- Lembretes passam a ser agendados: `DailyConfig.reminder_interval_minutes` (default 120) e `max_reminders`.

### Dashboard (app `dashboard`)
- Frontend dentro do monólito: templates Django + CSS próprio, sem build de JS nem SPA por agora. Se surgir necessidade de interatividade rica, avaliar HTMX antes de uma SPA.
- UI segue as diretrizes visuais do Discord (tokens de cor, layout rail/sidebar/área principal, tema escuro por omissão e claro via preferência do SO), para manter coerência com o ambiente de trabalho. Os tokens vivem em `apps/dashboard/static/dashboard/css/discord.css`.
- Autorização central em `apps/accounts/permissions.py` (papel -> capacidades, como dados). Provisório: Developer vê só os seus dailys; Tech Lead e Admin veem equipa e falhas de entrega; CEO vê apenas agregados. A confirmar com a organização.
- O dashboard mostra "por submeter", nunca "em falta"; sem rankings nem pontuação individual.
- Em produção, ficheiros estáticos precisam de serving dedicado (ex.: WhiteNoise ou proxy); decisão pendente para a Fase 6.

### Gestão pelo dashboard (não pelo /admin)
- Membros, equipas, projetos e definições do daily gerem-se no dashboard. O `/admin/` fica como ferramenta técnica de último recurso, não como fluxo de trabalho.
- Politica provisória: Admin gere membros e definições; Admin e Tech Lead gerem equipas e projetos; Tech Lead vê a lista de membros; Developer e CEO só leem equipas e projetos.
- Sem hard delete: desativar/arquivar. Ninguém pode alterar o próprio papel nem desativar a própria conta (evita ficar sem acesso).
- Membros criados sem palavra-passe só interagem pelo Discord; a palavra-passe é opcional e nunca vai para auditoria.
- O primeiro utilizador do dashboard continua a ser criado por `createsuperuser` (bootstrap); um superuser tem permissões de Admin.
- Questão em aberto: ligar projetos a dailys/bloqueios e permissões por equipa (um Tech Lead ver só a sua equipa).

## A confirmar durante a implementação

1. Versões exatas de Python, Django e `discord.py`.
2. APScheduler com processo dedicado ou Celery + Redis.
3. Horário de envio do daily e prazo de resposta.
4. Dias úteis, feriados, férias e política de ausência.
5. Papéis definitivos e respetivas permissões.
6. Se o CEO recebe apenas resumo semanal ou também alertas diários selecionados.
7. Se o daily é editável após submissão e até quando.
8. Canal Discord de relatórios e canal de anúncios.
9. Estratégia de deploy e orçamento de alojamento.
10. Integração GitHub por webhook/app e respetivas permissões.
11. Política de retenção de dailys e logs.

Não bloquear o desenvolvimento da fundação por questões que podem ser configuradas mais tarde. Para valores ainda desconhecidos, usar defaults explícitos e documentados.
