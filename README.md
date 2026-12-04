# AgentRelay

Menu de terminal para instalar/logar agentes CLI e continuar tarefas quando
uma cota acabar, transferindo uma memoria compacta em vez de todo o historico.
Projeto SDD.

## Comecar

Requisitos: **Python >=3.11**; **Node.js LTS/npm** para CLIs npm.
macOS/Linux. Nao exige pip, uv, SDK ou chave de API.

```sh
cd "/Users/guilherme.macedo/AI Projects/AgentRelay"
sh start.sh
```

Escolha **1** para instalar todas ou uma selecao e fazer os logins um a um.
O setup nao reinstala CLIs existentes. Cursor/Antigravity usam instaladores
oficiais baixados para revisao antes de executar. Logins ficam nas CLIs.
Na opcao **4**, escolha ordem e modelos. **Modelos sao remotos**; nao sao
baixados ou instalados. Use IDs listados pela sua conta. ENTER usa o padrao.

Catalogo: **codex -> agy -> cursor (`agent`) -> qwen -> copilot**.
Esta e uma ordem inicial configuravel, nao uma estimativa de custo.
Gemini CLI legado foi excluido. Qwen instalado com modelo desativado precisa
ser reconfigurado na propria CLI; nao e classificado como cota esgotada.

## Sessao portavel

Opcao **5** cria uma sessao; **6** continua. Cada mensagem usa uma chamada
na CLI atual, com checkpoint JSON. Se ocorrer cota explicita, tenta o proximo.

```sh
python3 -m agentrelay new "Implementar minha tarefa" --workspace "/caminho/do/projeto"
# copie o UUID impresso:
python3 -m agentrelay chat UUID
python3 -m agentrelay run UUID "Continue" --order codex,cursor,agy
python3 -m agentrelay run UUID "Edite o projeto" --edit --model cursor=ID_DA_CONTA
python3 -m agentrelay show UUID
python3 -m agentrelay export UUID
python3 -m agentrelay doctor
python3 -m agentrelay retry-quotas UUID
```

Use `--state-dir /caminho` antes do subcomando para outro armazenamento.
`export` produz texto para colar em qualquer agente. `checkpoint UUID arquivo.json`
importa uma memoria escrita/revisada por voce, nao sessoes privadas das CLIs.

## Instalacao global e uso por pasta

```sh
sh install.sh                      # symlink ~/.local/bin/agentrelay (sem sudo)
cd /seu/projeto && agentrelay go   # cria/retoma a sessao da pasta e inicia o live
agentrelay go --first copilot      # comeca por uma CLI especifica
agentrelay aliases --write         # opcional: `copilot`, `codex`... passam pelo AgentRelay
```

`go` reaproveita a sessao mais recente cuja workspace e a pasta atual. Com os
aliases, abrir `copilot` ja entra vigiado, e cada CLI seguinte tambem
(o terminal novo roda `agentrelay live` de novo). Aliases anexam um bloco
marcado ao `~/.zshrc`/`~/.bashrc`; apague-o para desfazer. Eles nao repassam
flags da CLI (ex.: `copilot --resume`); use o binario por caminho completo
nesses casos. Sessoes abertas fora do AgentRelay nao sao vigiadas.

## Modo ao vivo (TUI + troca automatica de terminal)

```sh
python3 -m agentrelay live UUID            # ou opcao 9 do menu
python3 -m agentrelay live UUID --order copilot,codex,cursor --model codex=ID
```

Roda a CLI interativa da vez neste terminal (via PTY, com as permissoes
padrao dela). Se a saida indicar cota esgotada, marca a CLI localmente, pede
confirmacao (10s, ENTER/`s` = trocar, `n` = cancelar), encerra a TUI e abre um
**novo terminal** (Terminal.app no macOS; x-terminal-emulator/gnome-terminal/
konsole/xterm no Linux) com a proxima CLI, que recebe o checkpoint e o fim da
saida anterior (3000 caracteres, sem codigos ANSI; log completo em
`sessions/UUID/live/`). O processo se repete a cada cota.

Limites: o checkpoint vem de `new`/`checkpoint`/turnos `run`; a conversa
interativa nao o atualiza sozinha, so a saida recente e repassada. A deteccao
e por texto da saida e pode ter falso positivo (por isso a confirmacao).
Sem terminal disponivel, o comando a executar manualmente e exibido.

## Memoria e economia

Guarda objetivo, restricoes, decisoes, progresso, referencias de arquivos e
proximo passo. **Limite: 8000 caracteres** (nao uma contagem exata de tokens).
Sem chamadas extras de resumo, transcript ou repeticao de codigo.
Cada resposta tem que cumprir o contrato; JSON invalido interrompe, nunca
finge continuidade. Logs ficam em `.agentrelay/sessions/UUID/turns/`.
Estado fica em `state.json`; nao apague para retomar.
CLIs cuja cota esgotou ficam marcadas e nao sao tentadas em cada nova mensagem.
Quando a cota real renovar, use a opcao **8** ou `retry-quotas`. Isso apenas
remove a marcacao local; nao renova creditos do fornecedor.

**Leitura por padrao.** `--edit` libera edicao conforme os mecanismos de cada
CLI, sem bypass global. Nem todos os fornecedores conseguem aprovar ferramentas
no modo print: uma negacao interrompe; use a CLI interativa quando necessario.
Nao e uma sandbox universal: as permissoes reais dependem de cada produto.

## O que nao promete

- Nao detecta saldo antes de acabar e nao garante gratuidade; confira planos,
  billing e variaveis de API da propria conta. Instalar CLI nao da creditos.
- Nao burla cota: apenas troca para outro provedor que voce tem direito de usar.
- Nao migra pensamentos internos nem toda a conversa nativa. Migra o ultimo
  checkpoint confirmado. Contexto anterior deve ser importado explicitamente.
- Falha no meio do turno pode deixar edicoes parciais: o proximo agente recebe
  aviso para inspecionar antes de repetir. Nao ha rollback automatico.
- Login/modelo desativado/rede/timeout nao sao falta de credito.
- Autenticacao ou execucao bem-sucedida de uma CLI nao garante acesso a outra.
- Estado/logs podem conter codigo sensivel. Mantenha local; nao publique.

## SDD e validacao

Constituicao em `.specify/memory/constitution.md`; spec/plan/tasks em
`specs/001-portable-sessions/`. Comandos `/speckit-*` instalados pelo Spec Kit.

```sh
python3 -m unittest discover -s tests -v
```

Nao foi criado um daemon nem um ciclo ilimitado de chamadas.

## Sessao dedicada deste projeto

- Sessao AgentRelay: `9be38c19-b792-4843-b349-1f9cb9067070` (estado local).
- Sessao Copilot independente: `ea4613fe-7aa8-4507-8ca1-ed6bc8cb12e5`.

```sh
copilot --resume ea4613fe-7aa8-4507-8ca1-ed6bc8cb12e5
```

Validacao: testes locais passaram e uma chamada real ao Codex confirmou o
transporte do checkpoint. A sessao Copilot foi criada com handoff separado.
Execucao real de tarefas via Cursor/Antigravity/Qwen nao foi validada nesta
implementacao; as flags foram verificadas em `--help`. Instalacao limpa em
outra maquina tambem nao foi executada. Nenhum login existente foi substituido.
