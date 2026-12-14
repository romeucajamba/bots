# Workflows

## 1. Daily diário

1. O scheduler identifica a data operacional no fuso configurado.
2. Seleciona membros ativos e elegíveis.
3. Cria/recupera um registo `NotificationDelivery` por membro/data.
4. Envia uma DM com botão para preencher o daily.
5. O botão abre um modal ou fluxo de interação Discord com:
   - Trabalho realizado.
   - Próximas prioridades.
   - Estado de bloqueio.
   - Notas para a equipa.
6. O backend valida a submissão e guarda `DailyReport`.
7. O daily passa para `SUBMITTED` e recebe `submitted_at`.
8. O bot publica o resumo no canal de relatórios, se essa opção estiver ativada.
9. Se houver bloqueio, cria ou atualiza um `Blocker` e alerta o responsável conforme as regras configuradas.
10. Regista o resultado do envio/publicação.

A submissão deve continuar guardada mesmo que a publicação no canal falhe. A publicação pode ser repetida sem duplicar relatórios.

## 2. Lembretes

- Enviar lembretes apenas a membros elegíveis cujo daily não foi submetido.
- Confirmar que a falha não foi causada por erro de DM ou por indisponibilidade do serviço.
- Limitar o número de lembretes.
- Permitir ausências e exceções de calendário.
- Não publicar publicamente uma lista de pessoas que não responderam sem uma decisão explícita da empresa.

## 3. Anúncio público

1. Utilizador autorizado executa `/announce`.
2. Escolhe `PUBLIC`.
3. Preenche título, conteúdo e data/hora opcional.
4. O bot mostra uma pré-visualização e pede confirmação.
5. O serviço valida permissões e destino.
6. Publica no canal configurado.
7. Guarda o ID da mensagem e resultado.
8. Regista a ação em auditoria.

## 4. Anúncio privado

1. Utilizador autorizado executa `/announce`.
2. Escolhe `PRIVATE`.
3. Seleciona os destinatários.
4. O bot apresenta pré-visualização e pede confirmação.
5. O sistema tenta enviar individualmente e regista o resultado de cada destinatário.
6. Falhas parciais não devem apagar entregas bem-sucedidas.
7. A opção de reconhecimento deve ser explícita e não deve ser confundida com confirmação de leitura técnica.

## 5. Bloqueios

1. Um membro usa `/blocker create` ou assinala um bloqueio no daily.
2. O bot recolhe descrição e, se necessário, severidade.
3. O bloqueio fica `OPEN`.
4. O Tech Lead recebe uma notificação.
5. O responsável atualiza o estado para `IN_PROGRESS` ou `RESOLVED`.
6. A resolução guarda data, responsável e notas.
7. Bloqueios abertos há muito tempo aparecem no resumo operacional.

## 6. Resumo diário/semanal

O relatório agrega:
- Dailys submetidos.
- Entregas e progresso declarados.
- Bloqueios abertos/resolvidos.
- PRs relevantes, quando GitHub estiver integrado.
- Dados de tempo, apenas quando Clockify estiver configurado.
- Falhas de sincronização e dados indisponíveis.

O relatório deve indicar a janela temporal e a origem dos dados. Não inventar métricas quando uma integração está desativada.

## 7. Falhas e recuperação

- Usar timeouts em chamadas externas.
- Repetir apenas erros transitórios.
- Não repetir cegamente ações que possam gerar mensagens duplicadas.
- Guardar estado de execução.
- Fornecer comandos administrativos para reprocessar uma entrega falhada.
- Logs devem permitir diagnóstico sem revelar segredos ou conteúdo privado desnecessário.
