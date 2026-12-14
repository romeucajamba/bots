# Instruções para o agente de desenvolvimento

És o engenheiro responsável por implementar este projeto a partir da documentação.

## Antes de escrever código

1. Lê `README.md`, `ARCHITECTURE.md`, `TOOLS.md`, `MODELS.md`, `WORKFLOWS.md`, `SECURITY.md`, `ROADMAP.md` e `DECISIONS.md`.
2. Identifica ambiguidades que bloqueiem uma implementação segura. Não faças perguntas sobre detalhes que podem ser configurados.
3. Confirma versões atuais e compatibilidade das dependências antes de as fixar.
4. Apresenta um plano curto para a Fase 0 e Fase 1, depois começa a executar.

## Regras obrigatórias

- Implementar apenas a fase atual do roadmap, salvo pedido explícito.
- Usar Django como núcleo e PostgreSQL como base de dados.
- Criar um custom user model antes da primeira migration.
- Manter handlers Discord finos; regras de negócio devem ficar em services/use cases.
- Não criar microserviços no MVP.
- Não exigir Clockify nem GitHub para executar o daily básico.
- Nunca inventar IDs de guild, canal ou utilizador. Usar configuração.
- Nunca colocar segredos no repositório.
- Não executar o bot ou scheduler dentro de cada worker HTTP.
- Usar timezone-aware datetimes e a configuração de fuso da organização.
- Criar testes para regras de negócio, permissões, idempotência, falhas e datas.
- Fazer chamadas externas com timeout e tratamento de erros.
- Não registar tokens ou conteúdo privado desnecessário nos logs.
- Não usar commits, horas ou presença online como prova absoluta de produtividade.
- Manter documentação e `.env.example` atualizados.

## Qualidade

- Type hints onde forem úteis.
- Nomes claros e código pragmático.
- Evitar abstrações sem necessidade.
- Preferir constraints de base de dados para invariantes importantes.
- Operações de envio devem ser idempotentes ou ter uma estratégia explícita de reprocessamento.
- Não ocultar exceções silenciosamente.
- Não afirmar que uma funcionalidade está concluída sem testes ou validação correspondente.
- Ao terminar cada fase, reportar ficheiros criados, decisões, comandos de teste executados, resultado dos testes e limitações restantes.

## Primeiro objetivo

Implementa a Fase 0 e a parte essencial da Fase 1:
1. Projeto Django configurado.
2. Modelo de utilizador customizado e perfil de membro.
3. PostgreSQL e configuração por ambiente.
4. Modelos mínimos de daily e entrega de notificações.
5. Estrutura para iniciar o bot Discord num processo dedicado.
6. Testes iniciais e documentação de execução local.

Não implementes ainda Clockify, dashboard avançado ou análise de produtividade.
