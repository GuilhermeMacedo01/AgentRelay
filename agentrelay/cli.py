import argparse
import os
import json
from pathlib import Path
import subprocess
import sys

from .core import RelayError, Store, handoff, relay, write_json
from .live import live
from .providers import PROVIDERS, executable, install, list_models, login

ROOT = Path(__file__).resolve().parent.parent


def load_config(store: Store) -> dict:
    path = store.root / "config.json"
    if path.exists():
        config = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(config.get("models"), dict):
            raise RelayError("Configuracao invalida: models.")
        return config
    return {"order": list(PROVIDERS), "models": {}}


def choose_provider() -> str:
    keys = list(PROVIDERS)
    for index, key in enumerate(keys, 1):
        status = "instalado" if executable(key) else "ausente"
        print(f"{index}. {PROVIDERS[key].name} [{key}] — {status}")
    selection = input("CLI (numero ou nome): ").strip()
    if selection in PROVIDERS:
        return selection
    if selection.isdigit() and 1 <= int(selection) <= len(keys):
        return keys[int(selection) - 1]
    raise RelayError("CLI invalida.")


def choose_session(store: Store) -> str:
    paths = sorted((store.root / "sessions").glob("*/state.json"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    if not paths:
        raise RelayError("Nenhuma sessao; crie uma primeiro.")
    for index, path in enumerate(paths, 1):
        state = json.loads(path.read_text(encoding="utf-8"))
        print(f"{index}. {state['id']} — {state['checkpoint']['objective'][:100]}")
    selection = input("Sessao: ").strip()
    if selection.isdigit() and 1 <= int(selection) <= len(paths):
        return paths[int(selection) - 1].parent.name
    raise RelayError("Sessao invalida.")


def setup(store: Store) -> None:
    print("CLIs sao instaladas; modelos sao remotos, escolhidos apos o login.")
    print("Python >=3.11 e Node.js/npm sao pre-requisitos; este programa nao usa API paga.")
    selected = input("CLIs (todas ou codex,agy,cursor,qwen,copilot): ").strip()
    keys = list(PROVIDERS) if selected == "todas" else selected.split(",")
    if not keys or any(key not in PROVIDERS for key in keys):
        raise RelayError("Selecao invalida.")
    failures = []
    for key in keys:
        try:
            install(key)
        except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
            print(f"Falha ao instalar {key}: {exc}")
            failures.append(key)
            continue
        if executable(key) and input(f"Fazer login em {key} agora? [s/N] ").lower() == "s":
            try:
                login(key, Path.cwd())
            except (RuntimeError, subprocess.CalledProcessError) as exc:
                print(f"Falha no login de {key}: {exc}")
                failures.append(key)
    if failures:
        raise RelayError(f"Setup incompleto: {', '.join(failures)}. Pode executar novamente.")
    print("Setup concluido. Selecione os modelos em 'Configurar ordem/modelos'.")


def configure(store: Store) -> None:
    config = load_config(store)
    raw = input(f"Ordem [{','.join(config['order'])}]: ").strip()
    if raw:
        order = raw.split(",")
        if len(set(order)) != len(order) or any(key not in PROVIDERS for key in order):
            raise RelayError("Ordem invalida.")
        config["order"] = order
    for key in config["order"]:
        print(f"{key}: o ID e do modelo remoto, nao de um pacote para instalar.")
        if input("Listar modelos da conta? [s/N] ").lower() == "s":
            list_models(key, Path.cwd())
        current = config["models"].get(key, "")
        value = input(f"Modelo [{current or 'padrao da CLI'}] (ENTER mantem, - limpa): ").strip()
        if value:
            config["models"][key] = "" if value == "-" else value
    write_json(store.root / "config.json", config)


def chat(store: Store, session_id: str) -> None:
    config = load_config(store)
    print("Chat portavel: /sair encerra; /memoria mostra checkpoint.")
    while True:
        request = input("\nVoce> ").strip()
        if request == "/sair":
            return
        if request == "/memoria":
            print(json.dumps(store.load(session_id)["checkpoint"], ensure_ascii=False, indent=2))
            continue
        if not request:
            continue
        try:
            answer, provider = relay(store, session_id, request, config["order"], config["models"])
            print(f"\n[{provider}]\n{answer}")
        except RelayError as exc:
            print(f"ERRO: {exc}")
            print("Use configurar para mudar a ordem/modelo; a sessao foi preservada.")
            return


def parse_models(config: dict, entries: list[str]) -> dict:
    models = dict(config["models"])
    for entry in entries:
        key, sep, value = entry.partition("=")
        if not sep or key not in PROVIDERS:
            raise RelayError("Modelo deve ser CLI=ID, com CLI conhecida.")
        models[key] = value
    return models


def find_session(store: Store, workspace: Path) -> str | None:
    best = None
    for path in (store.root / "sessions").glob("*/state.json"):
        state = json.loads(path.read_text(encoding="utf-8"))
        if state.get("workspace") == str(workspace.resolve()):
            if best is None or path.stat().st_mtime > best[0]:
                best = (path.stat().st_mtime, state["id"])
    return best[1] if best else None


def go(store: Store, workspace: Path, objective: str | None, order: list[str] | None,
       first: str | None, models: list[str]) -> None:
    config = load_config(store)
    order = order or config["order"]
    if first:
        if first not in PROVIDERS:
            raise RelayError("CLI inicial desconhecida.")
        order = [first] + [key for key in order if key != first]
    session_id = find_session(store, workspace)
    if session_id:
        print(f"Retomando a sessao {session_id} desta pasta.")
    else:
        objective = objective or input(
            f"Objetivo da sessao [Trabalho em {workspace.name}]: ").strip() or f"Trabalho em {workspace.name}"
        session_id = store.create(objective, workspace)
        print(f"Sessao criada: {session_id}")
    live(store, session_id, order, parse_models(config, models))


ALIAS_BEGIN, ALIAS_END = "# >>> agentrelay >>>", "# <<< agentrelay <<<"


def alias_block(providers: list[str]) -> str:
    lines = [f"alias {PROVIDERS[key].binary}='agentrelay go --first {key}'" for key in providers]
    return "\n".join([ALIAS_BEGIN, *lines, ALIAS_END]) + "\n"


def aliases(providers: list[str], write: bool) -> None:
    block = alias_block(providers)
    if not write:
        print(block + "Para gravar no seu shell: agentrelay aliases --write")
        return
    rc = Path.home() / (".zshrc" if Path(os.environ.get("SHELL", "")).name == "zsh" else ".bashrc")
    text = rc.read_text(encoding="utf-8") if rc.exists() else ""
    if ALIAS_BEGIN in text:
        raise RelayError(f"Bloco ja existe em {rc}; remova-o manualmente para regerar.")
    with rc.open("a", encoding="utf-8") as stream:
        stream.write(("\n" if text and not text.endswith("\n") else "") + block)
    print(f"Aliases gravados em {rc}. Abra um novo terminal. Para desfazer, apague o bloco marcado.")


def retry_quotas(store: Store, session_id: str) -> None:
    with store.lock(session_id):
        state = store.load(session_id)
        state.pop("exhausted", None)
        write_json(store.path(session_id) / "state.json", state)
    print("Marcacoes locais removidas. Isso NAO renova nem altera a cota dos fornecedores.")


def menu(store: Store) -> None:
    while True:
        print("\nAgentRelay — sessao portavel entre CLIs\n"
              "1. Setup (instalar selecionadas/todas + logins)\n"
              "2. Instalar uma CLI\n3. Login\n4. Configurar ordem/modelos\n"
              "5. Nova sessao\n6. Continuar chat\n7. Diagnostico local\n"
              "8. Reativar CLIs apos renovacao de cota\n"
              "9. Modo ao vivo (TUI + troca automatica de terminal)\n0. Sair")
        option = input("> ").strip()
        try:
            if option == "0":
                return
            if option == "1":
                setup(store)
            elif option == "2":
                install(choose_provider())
            elif option == "3":
                login(choose_provider(), Path.cwd())
            elif option == "4":
                configure(store)
            elif option == "5":
                workspace = Path(input("Workspace (ENTER = pasta atual): ").strip() or Path.cwd())
                session_id = store.create(input("Objetivo: ").strip(), workspace)
                print(f"Sessao criada: {session_id}")
                chat(store, session_id)
            elif option == "6":
                chat(store, choose_session(store))
            elif option == "7":
                doctor()
            elif option == "8":
                retry_quotas(store, choose_session(store))
            elif option == "9":
                config = load_config(store)
                live(store, choose_session(store), config["order"], config["models"])
            else:
                print("Opcao invalida.")
        except (RelayError, RuntimeError, OSError, subprocess.CalledProcessError) as exc:
            print(f"ERRO: {exc}")


def doctor() -> None:
    print("Diagnostico sem chamadas de IA; nao valida saldo/autenticacao.")
    for key in PROVIDERS:
        path = executable(key)
        print(f"{key}: {path or 'NAO INSTALADO'}")
    print("Gemini CLI legado nao faz parte do catalogo; use Antigravity (agy).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sessoes compactas entre CLIs de IA.")
    parser.add_argument("--state-dir", type=Path, default=ROOT / ".agentrelay")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("menu")
    commands.add_parser("setup")
    commands.add_parser("doctor")
    for name in ("install", "login", "models"):
        command = commands.add_parser(name)
        command.add_argument("provider", choices=PROVIDERS)
    new = commands.add_parser("new")
    new.add_argument("objective")
    new.add_argument("--workspace", type=Path, default=Path.cwd())
    run = commands.add_parser("run")
    run.add_argument("session")
    run.add_argument("request")
    run.add_argument("--order", help="Ex.: codex,agy,cursor,qwen,copilot")
    run.add_argument("--model", action="append", default=[], metavar="CLI=ID")
    run.add_argument("--edit", action="store_true", help="Permite edicoes conforme permissoes da CLI.")
    run.add_argument("--timeout", type=int, default=600)
    gop = commands.add_parser("go", help="Na pasta atual: cria/retoma a sessao e inicia o modo live.")
    gop.add_argument("objective", nargs="?")
    gop.add_argument("--first", help="CLI a usar primeiro (ex.: copilot).")
    gop.add_argument("--order", help="Ex.: codex,agy,cursor,qwen,copilot")
    gop.add_argument("--model", action="append", default=[], metavar="CLI=ID")
    ali = commands.add_parser("aliases", help="Mostra/grava aliases opcionais (ex.: copilot -> agentrelay).")
    ali.add_argument("--only", help="CLIs separadas por virgula; padrao: todas.")
    ali.add_argument("--write", action="store_true", help="Acrescenta bloco ao ~/.zshrc ou ~/.bashrc.")
    liv = commands.add_parser("live", help="TUI da CLI atual; ao esgotar a cota, abre novo terminal com a proxima.")
    liv.add_argument("session")
    liv.add_argument("--order", help="Ex.: codex,agy,cursor,qwen,copilot")
    liv.add_argument("--model", action="append", default=[], metavar="CLI=ID")
    for name in ("chat", "show", "export", "checkpoint", "retry-quotas"):
        command = commands.add_parser(name)
        command.add_argument("session")
        if name == "checkpoint":
            command.add_argument("file", type=Path)
    args = parser.parse_args()
    store = Store(args.state_dir)
    try:
        if args.command in (None, "menu"):
            menu(store)
        elif args.command == "setup":
            setup(store)
        elif args.command == "doctor":
            doctor()
        elif args.command == "install":
            install(args.provider)
        elif args.command == "login":
            login(args.provider, Path.cwd())
        elif args.command == "models":
            list_models(args.provider, Path.cwd())
        elif args.command == "new":
            print(store.create(args.objective, args.workspace))
        elif args.command == "chat":
            chat(store, args.session)
        elif args.command == "show":
            print(json.dumps(store.load(args.session), ensure_ascii=False, indent=2))
        elif args.command == "export":
            print(handoff(store.load(args.session), "Continue a partir de next_step."))
        elif args.command == "checkpoint":
            store.checkpoint(args.session, json.loads(args.file.read_text(encoding="utf-8")))
        elif args.command == "retry-quotas":
            retry_quotas(store, args.session)
        elif args.command == "go":
            go(store, Path.cwd(), args.objective,
               args.order.split(",") if args.order else None, args.first, args.model)
        elif args.command == "aliases":
            keys = args.only.split(",") if args.only else list(PROVIDERS)
            if any(key not in PROVIDERS for key in keys):
                raise RelayError("CLI desconhecida em --only.")
            aliases(keys, args.write)
        elif args.command == "live":
            config = load_config(store)
            order = args.order.split(",") if args.order is not None else config["order"]
            live(store, args.session, order, parse_models(config, args.model))
        elif args.command == "run":
            if args.timeout < 1:
                raise RelayError("Timeout deve ser positivo.")
            config = load_config(store)
            models = parse_models(config, args.model)
            order = args.order.split(",") if args.order is not None else config["order"]
            answer, provider = relay(store, args.session, args.request, order,
                                     models, args.edit, args.timeout)
            print(f"\n[{provider}]\n{answer}")
    except (RelayError, RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print("\nEncerrado. Checkpoints concluidos permanecem salvos.")
