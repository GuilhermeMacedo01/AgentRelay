# Plano 001

- Python >=3.11, biblioteca padrao, menu numerico e argparse.
- `providers.py`: catalogo curado, descoberta de PATH, instalador oficial,
  login/modelos e construcao de comandos sem shell=True.
- `core.py`: Store, contrato JSON compacto, logs, classificacao de cota,
  escrita atomica e failover sequencial.
- `cli.py`: setup, menu, new/chat/run/show/export/checkpoint.
- `.agentrelay/`: estado local ignorado pelo Git; nao acessa arquivos privados
  dos produtos. Cada turno guarda stdout/stderr e resposta final.
- Fixtures de unittest simulam quotas/erros sem cobrar chamadas de IA.
- Smoke test real separado, curto e limitado a confirmar uma sessao Copilot.
- Instaladores npm usam pacotes oficiais. Cursor/Antigravity sao baixados para
  arquivo temporario e requerem revisao/confirmacao antes de execucao.
- Sem bibliotecas de UI, SDKs pagos, daemon ou workflows de subagentes.

## Fontes de instalacao

- https://cursor.com/docs/cli/overview
- https://antigravity.google/docs/cli/install
- https://github.com/QwenLM/qwen-code-docs
- https://github.com/openai/codex
- https://docs.github.com/en/copilot/how-tos/copilot-cli

Flags verificadas com --help das CLIs locais em 2026-11-25.
