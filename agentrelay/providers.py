from dataclasses import dataclass
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import urllib.request
import hashlib


@dataclass(frozen=True)
class Provider:
    name: str
    binary: str
    installer: str
    login: tuple[str, ...]
    models: tuple[str, ...]


PROVIDERS = {
    "codex": Provider("OpenAI Codex", "codex", "@openai/codex", ("login",), ()),
    "agy": Provider("Google Antigravity", "agy",
                    "https://antigravity.google/cli/install.sh", (), ("models",)),
    "cursor": Provider("Cursor", "agent", "https://cursor.com/install",
                       ("login",), ("models",)),
    "qwen": Provider("Qwen Code", "qwen", "@qwen-code/qwen-code", (), ("--list-models",)),
    "copilot": Provider("GitHub Copilot", "copilot", "@github/copilot",
                        ("login",), ()),
}


def executable(key: str) -> str | None:
    binary = PROVIDERS[key].binary
    found = shutil.which(binary)
    if found:
        return found
    for directory in (Path.home() / ".local/bin", Path.home() / ".cursor/bin"):
        candidate = directory / binary
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def checked(command: list[str], cwd: Path | None = None) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def install(key: str) -> None:
    provider = PROVIDERS[key]
    if executable(key):
        print(f"{provider.name}: ja instalado; nenhuma alteracao.")
        return
    source = provider.installer
    if source.startswith("@"):
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("Node.js/npm ausente. Instale Node.js LTS antes do setup.")
        checked([npm, "install", "-g", source])
        return
    if os.name != "posix":
        raise RuntimeError("Instaladores nativos deste MVP suportam macOS/Linux.")
    # Download first, show provenance, and let the user inspect before executing.
    with urllib.request.urlopen(source, timeout=30) as response:
        script = response.read()
        if not response.url.startswith("https://"):
            raise RuntimeError("Redirecionamento para instalador sem HTTPS.")
    with tempfile.TemporaryDirectory(prefix="agentrelay-install-") as tmp:
        path = Path(tmp) / "install.sh"
        path.write_bytes(script)
        print(f"Fonte oficial: {source}\nSHA256: {hashlib.sha256(script).hexdigest()}")
        print(f"Revise o script em outro terminal: {path}")
        if input("Executar este instalador? [s/N] ").strip().lower() != "s":
            raise RuntimeError("Instalacao cancelada; CLI continua ausente.")
        checked(["bash", str(path)])
    if not executable(key):
        raise RuntimeError("Instalador terminou, mas a CLI nao foi localizada no PATH.")


def login(key: str, workspace: Path) -> None:
    binary = executable(key)
    if not binary:
        raise RuntimeError(f"{key}: instale primeiro.")
    print("Autenticacao na CLI oficial. Nao cole senhas/tokens no AgentRelay.")
    if not PROVIDERS[key].login:
        print("Abra /auth se necessario; ao concluir, saia da CLI para voltar ao menu.")
    checked([binary, *PROVIDERS[key].login], cwd=workspace)


def list_models(key: str, workspace: Path) -> None:
    binary = executable(key)
    if not binary:
        raise RuntimeError(f"{key}: instale primeiro.")
    command = PROVIDERS[key].models
    if not command:
        print("Consulte /model na CLI interativa. IDs dependem da conta/plano.")
        return
    checked([binary, *command], cwd=workspace)


def command(key: str, prompt: str, model: str, edit: bool, reply: Path) -> list[str]:
    binary = executable(key)
    if not binary:
        raise RuntimeError(f"{key}: CLI nao instalada.")
    model_args = ["--model", model] if model else []
    if key == "codex":
        return [binary, "exec", "--skip-git-repo-check", "--color", "never",
                "--sandbox", "workspace-write" if edit else "read-only",
                "--output-last-message", str(reply), *model_args, prompt]
    if key == "agy":
        return [binary, "--mode", "accept-edits" if edit else "plan",
                "--output-format", "text", *model_args, "-p", prompt]
    if key == "cursor":
        mode = [] if edit else ["--mode", "ask"]
        return [binary, *mode, "--output-format", "text", *model_args, "-p", prompt]
    if key == "qwen":
        permissions = ["--permission-mode", "accept_edits"] if edit else ["--tools", ""]
        return [binary, *permissions, *model_args, "--print", prompt]
    if key == "copilot":
        permissions = ["--allow-tool", "write"] if edit else ["--available-tools", ""]
        return [binary, *permissions, *model_args, "--silent", "--prompt", prompt]
    raise RuntimeError(f"Adaptador nao implementado: {key}")


def interactive_command(key: str, prompt: str, model: str) -> list[str]:
    """Interactive TUI with an initial prompt; permissions stay at each CLI's default."""
    binary = executable(key)
    if not binary:
        raise RuntimeError(f"{key}: CLI nao instalada.")
    model_args = ["--model", model] if model else []
    if key in ("codex", "cursor"):
        return [binary, *model_args, prompt]
    if key in ("agy", "qwen", "copilot"):
        return [binary, *model_args, "-i", prompt]
    raise RuntimeError(f"Adaptador nao implementado: {key}")
