# AgentRelay Constitution

## Principios

1. Spec antes de implementacao: spec -> plan -> tasks -> verificacao.
2. Uma sessao portavel nao e o historico privado de outro produto. Transferir
   objetivo, restricoes, decisoes, progresso, referencias e proximo passo.
3. Economia: checkpoint <= 8000 caracteres, sem resumos recursivos pagos,
   sem transcript completo e sem reenviar codigo desnecessario.
4. Failover somente por cota explicita; login, rede, modelo desativado, timeout
   ou resposta invalida devem interromper e expor a falha.
5. Credenciais ficam nas CLIs oficiais. Nao importar tokens/senhas nem mudar
   as configuracoes de autenticacao do usuario.
6. Sem bypass de permissoes; leitura como padrao, edicao somente opt-in.
7. Nao prometer uso gratuito: planos, cotas e billing sao externos. Um
   fallback nao pode servir para contornar uma restricao de acesso.
8. Alteracoes no workspace sobrevivem a uma falha: nao reverter nem repetir
   operacoes sem verificar o estado atual.

**Version**: 1.0.0 | **Ratified**: 2026-11-25 | **Last Amended**: 2026-11-25
