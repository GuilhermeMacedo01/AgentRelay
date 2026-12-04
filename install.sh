#!/bin/sh
# Instala o comando global `agentrelay` (symlink em ~/.local/bin). Nao usa sudo.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
target="${AGENTRELAY_BIN_DIR:-$HOME/.local/bin}"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || { echo "Requer Python >=3.11" >&2; exit 1; }
chmod +x "$here/bin/agentrelay"
mkdir -p "$target"
ln -sf "$here/bin/agentrelay" "$target/agentrelay"
echo "Instalado: $target/agentrelay"
case ":$PATH:" in
  *":$target:"*) ;;
  *) echo "Adicione ao PATH: export PATH=\"$target:\$PATH\"" ;;
esac
echo "Uso: cd /seu/projeto && agentrelay go"
