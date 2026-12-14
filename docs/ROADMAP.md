# Roadmap de implementação

## Fase 0 — Fundação

- [x] Confirmar versões suportadas de Python e Django.
- [x] Criar projeto Django e modelo de utilizador customizado.
- [x] Configurar PostgreSQL, env vars e Docker Compose.
- [x] Adicionar Ruff, pytest, pytest-django e CI.
- [x] Criar logging e página de health check.
- [x] Criar documentação de setup e `.env.example`.
- [x] Confirmar estratégia do processo Discord e scheduler.

**Critério de conclusão:** aplicação inicia localmente, migrações correm, testes passam e nenhum segredo é necessário no código.

## Fase 1 — Daily MVP

- [x] Associar membro interno a Discord ID.
- [x] Implementar configuração de horário e fuso.
- [x] Criar modelos DailyReport e NotificationDelivery.
- [x] Implementar envio de DM.
- [ ] Implementar formulário Discord para daily. _(modal implementado, ainda não validado contra o Discord real)_
- [x] Guardar submissões no PostgreSQL.
- [x] Publicar daily no canal de relatórios.
- [x] Implementar lembretes com limite.
- [x] Tratar DMs falhadas e falhas de publicação.
- [x] Adicionar testes de idempotência, permissões e fuso horário.

**Critério de conclusão:** daily completo funciona ponta a ponta em ambiente de teste, sem duplicação quando o job é repetido.

## Fase 2 — Anúncios e bloqueios

- [ ] Criar anúncios públicos e privados.
- [ ] Implementar pré-visualização e confirmação.
- [ ] Guardar entregas individuais e falhas parciais.
- [ ] Implementar comandos para criar/listar/atualizar bloqueios.
- [ ] Alertar Tech Lead sobre bloqueios.
- [ ] Criar audit log para ações sensíveis.
- [ ] Testar permissões de todos os papéis.

**Critério de conclusão:** anúncios e bloqueios têm histórico e controlo de acesso testado.

## Fase 3 — Relatórios

- [ ] Resumo diário para Tech Lead.
- [ ] Resumo semanal executivo.
- [ ] Agregação de dailys e bloqueios.
- [ ] Indicação explícita de dados ausentes.
- [ ] Testes de datas, semanas, fuso e membros inativos.

**Critério de conclusão:** relatórios consistentes, sem inferências não sustentadas.

## Fase 4 — GitHub

- [ ] Configurar webhook/app com permissões mínimas.
- [ ] Validar assinaturas.
- [ ] Processar eventos de forma idempotente.
- [ ] Notificar PRs abertas, reviews pendentes e merges.
- [ ] Relacionar PRs com issues e dailys quando houver referências.
- [ ] Mostrar falhas de sincronização.

**Critério de conclusão:** eventos repetidos não criam duplicados e falhas são recuperáveis.

## Fase 5 — Clockify opcional

- [ ] Confirmar plano, limites, preços e acesso API atuais.
- [ ] Criar configuração opcional de workspace.
- [ ] Mapear membros internos a utilizadores externos.
- [ ] Importar time entries com limites e tratamento de rate limit.
- [ ] Mostrar totais por projeto/período.
- [ ] Garantir que a aplicação continua funcional sem Clockify.

**Critério de conclusão:** integração pode ser ativada/desativada sem afetar o daily ou os relatórios básicos.

## Fase 6 — Produção

- [ ] Configurar servidor e domínio/HTTPS, se necessário.
- [ ] Separar processos web, bot e worker.
- [ ] Configurar backups e teste de restauro.
- [ ] Configurar monitorização e alertas de erros.
- [ ] Documentar deploy, rollback e rotação de tokens.
- [ ] Fazer piloto com um grupo pequeno antes de ativar para toda a organização.
