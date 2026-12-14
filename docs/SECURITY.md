# Segurança, permissões e privacidade

## 1. Princípios

- Recolher apenas dados necessários para coordenação do trabalho.
- Informar a equipa sobre que dados são recolhidos, quem os vê e como são usados.
- Não tratar métricas como prova absoluta de produtividade.
- Restringir dados individuais a pessoas com necessidade operacional.
- Separar avisos públicos de comunicações privadas.
- Guardar um histórico de ações administrativas.

## 2. Autorização

Criar um serviço central de autorização. Não confiar apenas nos roles ou permissões configurados na interface do Discord.

Regras iniciais sugeridas:
- Developer: criar/editar o próprio daily conforme a política, consultar os próprios registos e criar bloqueios.
- Tech Lead: consultar dailys da equipa, gerir bloqueios e gerar relatórios operacionais.
- CEO: consultar relatórios executivos e publicar anúncios conforme a política aprovada.
- Admin: gerir configurações e associações de utilizadores.

Estas regras devem ser configuráveis e confirmadas com a organização. Evitar dar ao CEO ou a qualquer papel acesso automático a todos os detalhes privados se não for necessário.

## 3. Discord

- Guardar o token do bot apenas em segredo/env var.
- Ativar apenas os intents necessários.
- Usar IDs de Discord, não usernames, para associação.
- Validar o utilizador e a guild em cada interação.
- Restringir comandos administrativos.
- Tratar erros de DMs bloqueadas e limites de rate.
- Não expor relatórios privados em canais públicos.

## 4. HTTP e webhooks

- Usar HTTPS em produção.
- Validar assinatura de webhooks quando suportada.
- Validar payloads e limitar tamanho.
- Aplicar idempotência por delivery/event ID.
- Configurar timeouts e limites.
- Não aceitar comandos administrativos por endpoints sem autenticação.

## 5. Dados e logs

- Não registar tokens, passwords ou cabeçalhos de autorização.
- Evitar guardar conteúdo completo de DMs no log técnico.
- Limitar e validar campos de texto.
- Proteger backups e restringir acesso à base de dados.
- Definir retenção dos dados e um processo de correção/eliminação conforme as regras da empresa.
- Em relatórios, apresentar dados agregados quando o detalhe individual não for necessário.

## 6. Política de monitorização

O sistema não deve:
- Capturar screenshots.
- Registar teclado ou rato.
- Monitorizar presença online como prova de trabalho.
- Penalizar automaticamente alguém por ausência de commits.
- Criar rankings de produtividade baseados apenas em horas, commits ou quantidade de PRs.

O sistema pode:
- Mostrar tendências e bloqueios.
- Comparar estimativas e resultados quando houver contexto.
- Alertar sobre PRs pendentes e dependências.
- Pedir esclarecimento sobre registos em falta.
- Ajudar o Tech Lead a identificar problemas de processo.

## 7. Operação

- Configurar `DEBUG=False` em produção.
- Definir `ALLOWED_HOSTS`.
- Usar `SECRET_KEY` forte e exclusiva por ambiente.
- Manter dependências atualizadas.
- Aplicar migrações de forma controlada.
- Fazer backups e testar restauros.
- Documentar rotação de tokens e resposta a incidentes.
