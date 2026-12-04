# Spec 001: Sessoes portaveis entre agentes CLI

**Created**: 2026-11-25 | **Status**: Implementada; testes locais e smoke Codex aprovados

## Historias

- US1 (P1): instalar todas ou selecionar CLIs num menu, fazer login uma a uma
  e escolher IDs de modelos oferecidos pela conta.
- US2 (P1): continuar uma tarefa em outra CLI quando a cota da atual terminar.
- US3 (P1): retomar a mesma memoria em outra execucao, sem reenviar historico.
- US4 (P2): escolher manualmente a ordem de agentes/modelos e exportar handoff.

## Requisitos e aceitacao

- FR01: catalogo inicial: Codex, Antigravity, Cursor (`agent`), Qwen e Copilot.
  Nao instalar Gemini CLI legado, descontinuado para contas pessoais.
- FR02: setup unico com selecao "todas", instaladores oficiais e login nativo.
  CLIs presentes nao sao reinstaladas; cancelamento/falhas ficam visiveis.
- FR03: modelos remotos nao sao pacotes instalaveis. IDs nao sao inventados;
  listagem e escolha sao por conta/CLI.
- FR04: memorias com objective, constraints, decisions, progress, files,
  next_step, <=8000 caracteres. Sem truncamento silencioso.
- FR05: cada turno recebe somente checkpoint + pedido atual + contrato.
  Sem importar bancos de sessao/autenticacao dos fornecedores.
- FR06: cota explicita transfere para a proxima CLI no maximo uma vez por CLI.
  Falha desconhecida ou resposta invalida preserva checkpoint e interrompe.
- FR07: resposta e checkpoint atualizados com escrita atomica. Logs locais
  separados da memoria, nao reenviados por padrao.
- FR08: leitura e padrao; --edit opt-in, sem permissoes irrestritas.
- Testes de aceitacao

1. Cota no primeiro agente -> segundo recebe as mesmas decisoes e next_step.
2. Login/modelo invalido -> segundo nao e chamado; memoria anterior intacta.
3. Cotas em todos -> erro claro; memoria recuperavel em nova execucao.
4. Checkpoint grande/invalido -> rejeicao sem perder memoria.
5. Nova execucao -> sessao salva fornece contexto sem transcript.
6. Instalador de CLI existente -> nao executa npm/script de instalacao.

## Limites

Nao pode prever o saldo, resetar cotas, migrar pensamentos internos nem
recuperar um progresso que a CLI nunca entregou. Uma falha no meio do turno
pode deixar edicoes parciais. Fallback carrega ultimo checkpoint confirmado
e instrui verificar arquivos. Cotas sao identificadas por mensagens explicitas;
novas mensagens de fornecedores podem exigir ajuste do adaptador.
