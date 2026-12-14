# Modelo de dados

Este documento define o modelo conceptual. O agente pode ajustar detalhes de implementação, mas deve documentar qualquer alteração relevante.

## 1. Relações principais

```text
User 1 ─── 1 MemberProfile
MemberProfile 1 ─── N DailyReport
DailyReport 1 ─── N Blocker (opcional)
User 1 ─── N Announcement (autor)
Announcement N ─── N MemberProfile (destinatários)
Announcement 1 ─── N DeliveryAttempt
User 1 ─── N AuditEvent (ator)
IntegrationEvent (eventos externos idempotentes)
ScheduledJob / NotificationDelivery (estado de envios, conforme implementação)
```

## 2. `User` e `MemberProfile`

Criar um modelo de utilizador customizado Django antes da primeira migration, mesmo que a autenticação inicial seja limitada ao admin.

`MemberProfile`:
- `user`: OneToOne para o utilizador.
- `discord_user_id`: ID Discord único, nullable até ser associado.
- `display_name`: nome apresentado.
- `role`: `CEO`, `TECH_LEAD`, `DEVELOPER`, `ADMIN` ou outro papel explicitamente aprovado.
- `is_active`: elegibilidade operacional.
- `timezone`: opcional; por omissão usa o fuso da organização.
- `created_at`, `updated_at`.

Não usar username Discord como chave única. O Discord ID é mais estável.

## 3. `DailyReport`

Campos sugeridos:
- `member`: FK para `MemberProfile`.
- `work_date`: data a que o relatório diz respeito.
- `completed_work`: texto obrigatório, com tamanho máximo razoável.
- `next_priorities`: texto opcional.
- `blocker_status`: `NONE`, `NEEDS_HELP`, `BLOCKED`.
- `team_notes`: texto opcional.
- `status`: `DRAFT`, `SUBMITTED`, `REVIEWED`, `CANCELLED`.
- `submitted_at`: nullable.
- `reviewed_at`: nullable.
- `reviewed_by`: FK nullable para User.
- `created_at`, `updated_at`.

Restrições:
- `UniqueConstraint(member, work_date)` para impedir múltiplos relatórios por membro/data.
- A edição após submissão deve seguir uma regra explícita.
- Não guardar a resposta apenas na mensagem Discord.
- O envio da DM e a submissão do daily são estados diferentes.

## 4. `DailyPrompt` ou configuração de daily

Configuração por organização:
- `enabled`.
- `send_time`.
- `timezone`.
- `reminder_time` ou política de lembrete.
- `reports_channel_id`.
- `eligible_roles`.
- `max_reminders`.
- `created_at`, `updated_at`.

Se existir apenas uma organização inicialmente, ainda assim evitar espalhar IDs e horários pelo código. Uma configuração única pode ser suficiente.

## 5. `Blocker`

Campos:
- `title`.
- `description`.
- `created_by`: membro que reportou.
- `assignee`: nullable.
- `daily_report`: nullable FK.
- `status`: `OPEN`, `IN_PROGRESS`, `RESOLVED`, `WONT_FIX`.
- `severity`: `LOW`, `MEDIUM`, `HIGH`.
- `created_at`, `updated_at`, `resolved_at`.
- `resolution_notes`: opcional.

Guardar histórico de alterações de estado ou criar eventos de auditoria. Não apagar bloqueios resolvidos.

## 6. `Announcement`

Campos:
- `author`.
- `title`.
- `body`.
- `visibility`: `PUBLIC` ou `PRIVATE`.
- `status`: `DRAFT`, `SCHEDULED`, `SENDING`, `SENT`, `PARTIAL_FAILURE`, `FAILED`, `CANCELLED`.
- `scheduled_at`: nullable.
- `published_at`: nullable.
- `discord_channel_id`: nullable.
- `requires_acknowledgement`: boolean.
- `created_at`, `updated_at`.

Destinatários:
- Relação N:N com membros, ou modelo `AnnouncementRecipient` quando for necessário guardar estado individual.

`AnnouncementRecipient`:
- `announcement`.
- `member`.
- `delivery_status`.
- `delivered_at`.
- `acknowledged_at`.
- `error_code`/`error_summary` sem segredos.

## 7. `NotificationDelivery`

Registar envios operacionais:
- `kind`: daily prompt, reminder, report, announcement ou outro tipo controlado.
- `recipient`: nullable quando o destino for um canal.
- `target_id`: canal ou identificador externo.
- `business_date`: data operacional, quando aplicável.
- `status`: `PENDING`, `SENT`, `FAILED`, `RETRYING`.
- `attempt_count`.
- `external_message_id`: nullable.
- `last_error_code`: nullable.
- `created_at`, `sent_at`, `updated_at`.

Criar uma chave idempotente apropriada para o tipo de notificação. A restrição exata depende de permitir ou não reenvios manuais.

## 8. `AuditEvent`

Campos:
- `actor`: nullable para ação de sistema.
- `action`.
- `object_type`.
- `object_id`.
- `metadata`: JSON limitado a dados não sensíveis.
- `created_at`.

Auditar, pelo menos:
- Alteração de configurações.
- Publicação/cancelamento de anúncios.
- Alterações de papéis e associação Discord.
- Alterações administrativas em dailys e bloqueios.
- Reenvios manuais de notificações.

Não registar tokens, passwords, conteúdo completo de DMs privadas nem dados desnecessários.

## 8.1 `Team` e `Project` (provisório)

Não estavam no desenho inicial; adicionados a pedido para gerir a organização no dashboard. **Rever com a organização.**

- `Team`: `name` (único), `description`, `lead` (FK nullable para `MemberProfile`), `members` (N:N, só membros ativos), `is_active`. O líder é sempre incluído nos membros.
- `Project`: `name` (único), `description`, `status` (`ACTIVE`, `ON_HOLD`, `ARCHIVED`), `team` (FK nullable).
- Nada é apagado: equipas ficam inativas e projetos arquivados.
- Ainda sem ligação entre projetos e dailys/bloqueios; só entra se houver caso de uso aprovado.

`AuditEvent` já existe (`apps/audit`): a gestão de membros, equipas, projetos e definições do daily regista autor, ação, objeto e diferenças (valores antigos/novos), nunca palavras-passe. Anúncios e reenvios manuais ainda não são auditados.

## 9. Integrações futuras

### GitHub
Modelos possíveis: `RepositoryConnection`, `IntegrationEvent`, `PullRequestSnapshot` ou uma cache equivalente. Só criar os modelos necessários para os casos de uso aprovados. Usar o ID do evento/delivery para idempotência.

### Clockify
A integração deve mapear membros internos para utilizadores do Clockify e importar time entries apenas se configurado. Não assumir que os dados estarão disponíveis em todos os ambientes nem usar horas registadas como prova absoluta de produtividade.

## 10. Regras de domínio

- Uma DM falhada não equivale a um daily em falta.
- Um daily não submetido não significa automaticamente ausência ou falta de trabalho.
- Um bloqueio não pode ser marcado resolvido sem guardar o estado final e timestamp.
- Os relatórios devem distinguir zero, desconhecido e dado não sincronizado.
- Usar timestamps com timezone e datas de trabalho separadas dos timestamps.
