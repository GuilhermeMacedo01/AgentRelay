# AgentRelay

Leia `.specify/memory/constitution.md` e `specs/001-portable-sessions/`.

Validacao: `python3 -m unittest discover -s tests -v`.

Runtime: Python >=3.11, biblioteca padrao; nenhum SDK de IA.

Preserve checkpoints ao falhar. Nao leia credenciais das CLIs.
Nao substitua erros genericos por fallback. Nao use flags "yolo", "force" ou
"dangerously-skip-permissions". IDs de modelos sao definidos pelo usuario.
