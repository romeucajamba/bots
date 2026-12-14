# Arquitetura

## 1. Visão geral

O projeto será um **monólito modular Django**. O Discord Bot e o processo de tarefas agendadas podem correr em processos separados, mas partilham o mesmo código, domínio e base de dados.

```text
Discord
  ├── Slash commands / interactions
  ├── DMs / modals / buttons
  └── Eventos e notificações
          |
          v
Discord Adapter (discord.py)
          |
          v
Application Services
  ├── Daily Service
  ├── Announcement Service
  ├── Blocker Service
  ├── Reporting Service
  └── Integration Services
          |
          v
Django ORM / Domain Models
          |
          v
PostgreSQL

Worker / Scheduler
  ├── Envio de dailys
  ├── Lembretes
  ├── Publicação de relatórios
  ├── Sincronização de integrações
  └── Reprocessamento seguro de tarefas
```

## 2. Princípios arquiteturais

- **Monólito modular:** apps Django separados por domínio, sem serviços distribuídos no MVP.
- **Separação de responsabilidades:** handlers do Discord validam a interação e chamam serviços; não contêm regras de negócio complexas.
- **Persistência durável:** o estado relevante deve estar na base de dados, não apenas na memória do bot.
- **Idempotência:** uma tarefa repetida não pode criar dailys duplicados nem publicar o mesmo relatório várias vezes sem controlo.
- **Configuração por ambiente:** horários, IDs de canais, guild ID e segredos vêm de configuração/env vars ou de modelos administrativos.
- **Integrações substituíveis:** GitHub e Clockify não podem ser dependências do domínio central.
- **Observabilidade:** logs estruturados, erros rastreáveis e estado das tarefas.
- **Fuso horário:** usar `USE_TZ=True`; guardar timestamps com timezone e configurar o fuso da organização explicitamente (por exemplo, `Africa/Luanda`), sem assumir o fuso do servidor.

## 3. Apps Django

### `accounts`
- Perfil interno do membro.
- Ligação ao Discord ID.
- Papel operacional.
- Estado ativo/inativo.
- Preferências de notificações e fuso, se necessário.

Usar o modelo de utilizador customizado desde o início, definido antes da primeira migration. Não usar Discord ID como identificador primário do utilizador.

### `dailys`
- Definição/configuração do daily.
- Daily por membro e data de trabalho.
- Respostas e estados de submissão.
- Regras de edição, submissão e publicação.

### `blockers`
- Registo de impedimentos.
- Responsável e estado.
- Histórico de alterações.
- Ligação opcional ao daily ou a issue externa.

### `announcements`
- Anúncios públicos, privados ou agendados.
- Destinatários e estado de entrega.
- Confirmação de leitura/reconhecimento quando solicitada.
- Registo do autor.

### `reports`
- Geração de resumos diários/semanais.
- Não deve recalcular dados de forma diferente em cada canal; usar serviços de agregação comuns.
- Os relatórios devem distinguir dados confirmados de dados ausentes.

### `integrations`
- Adaptadores e clientes externos.
- Subapps ou pacotes internos para Discord, GitHub e Clockify.
- Credenciais apenas em variáveis de ambiente/gestor de segredos.
- Webhooks autenticados e idempotentes.

### `audit`
- Registo de ações administrativas relevantes.
- Autor, ação, objeto, timestamp e metadados não sensíveis.
- Nunca guardar tokens, passwords ou conteúdo secreto em logs.

## 4. Processos de execução

No desenvolvimento, pode existir um comando Django para cada processo:

- `runserver`: interface HTTP e endpoints de integração.
- `run_discord_bot`: inicia o cliente Discord.
- `run_scheduler` ou worker equivalente: executa tarefas agendadas.

Não iniciar o bot Discord nem um scheduler em cada worker HTTP. Isso pode provocar múltiplas conexões, envios duplicados e jobs concorrentes.

## 5. Agendamento

Os horários de envio devem ser configuráveis e usar o fuso horário da organização.

O envio de daily deve:
1. Encontrar membros ativos e elegíveis.
2. Criar ou recuperar o registo de envio para a data.
3. Tentar enviar a DM.
4. Guardar o resultado e o identificador da mensagem, quando disponível.
5. Repetir falhas transitórias com limite e backoff.
6. Não criar novos registos nem enviar duplicados sem uma regra explícita.

Se o bot não conseguir enviar uma DM (por exemplo, por configurações de privacidade), registar o erro e notificar um responsável por um canal operacional apropriado. Não marcar o membro como não responsivo por falha técnica.

## 6. Integrações

### Discord
- Usar slash commands e componentes nativos (buttons/modals) sempre que possível.
- Associar utilizadores por Discord snowflake ID.
- Validar permissões no backend, não apenas na visibilidade do comando.
- Respeitar limites de rate e erros da API.

### GitHub
- Fase posterior ao MVP.
- Preferir webhooks para eventos e API para consultas adicionais.
- Validar assinatura de webhooks.
- Processar eventos de forma idempotente usando o delivery ID.
- Commits e PRs são sinais de atividade técnica, não uma medida individual completa de produtividade.

### Clockify
- Integração opcional e não bloqueante.
- Confirmar limites e custos atuais antes de implementar.
- Não assumir que a organização tem plano gratuito suficiente.
- Se a integração não estiver configurada, o sistema deve funcionar normalmente.

## 7. Segurança e resiliência

- Segredos em env vars ou secret manager.
- Verificação de permissões em cada ação.
- Proteção contra duplicação e concorrência.
- Timeouts em chamadas externas.
- Retries apenas para falhas transitórias.
- Logs sem dados pessoais desnecessários.
- Backups de PostgreSQL e teste periódico de restauro.
- Migrações versionadas.
- Testes para regras de acesso e ações sensíveis.

## 8. O que não fazer no MVP

- Não dividir em microserviços.
- Não criar um sistema de pontuação individual de produtividade.
- Não recolher screenshots, atividade de teclado ou presença contínua.
- Não tornar Clockify obrigatório.
- Não construir dashboard avançado antes de validar os fluxos de daily e bloqueios.
