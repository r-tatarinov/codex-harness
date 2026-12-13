import argparse
import importlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import get_args

from .errors import OPERATION_ERRORS
from .installation_schema import InstructionAction


def configure_init(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--global",
        dest="global_scope",
        action="store_true",
        help="Configure defaults and hooks for all trusted Codex projects",
    )
    parser.add_argument("--profile", choices=["recommended", "strict", "custom"])
    parser.add_argument("--languages")
    parser.add_argument("--analyzers")
    parser.add_argument(
        "--prepare-nuxt", action=argparse.BooleanOptionalAction, default=None
    )
    parser.add_argument("--package-manager", choices=["npm", "pnpm", "yarn"])
    parser.add_argument("--install-deps", action="store_true")
    parser.add_argument(
        "--instructions",
        choices=get_args(InstructionAction),
        help="Keep (default), install/update or remove the Harness block in project AGENTS.md",
    )
    parser.add_argument("--non-interactive", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--pwa", action="store_true", help="Open graphical setup")
    configure_server(parser)


def configure_server(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--port", type=int, help="Local port (default 8765)")
    parser.add_argument(
        "--no-browser", action="store_true", help="Print the local connection URL"
    )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="codex-harness")
    subcommands = parser.add_subparsers(dest="command", required=True)
    doctor = subcommands.add_parser(
        "doctor", help="Inspect installation and safely exercise both hooks"
    )
    doctor.add_argument("--cwd", type=Path, default=Path.cwd())
    doctor.add_argument("--json", action="store_true")
    initialize = subcommands.add_parser("init", help="Preview and initialize a project")
    initialize.add_argument("--cwd", type=Path, default=Path.cwd())
    initialize.set_defaults(json=False)
    configure_init(initialize)
    ui = subcommands.add_parser("ui", help="Open the local Harness dashboard")
    ui.add_argument("--cwd", type=Path, help="Open a specific project directory")
    configure_server(ui)
    policy = subcommands.add_parser(
        "policy", help="Inspect or explicitly approve a project policy"
    )
    policy.add_argument("--cwd", type=Path, default=Path.cwd())
    policy.add_argument("--approve")
    policy.set_defaults(json=False)
    arguments = parser.parse_args()
    if arguments.command == "init":
        validate_init(parser, arguments)
    port = getattr(arguments, "port", None)
    if port is not None and not 1 <= port <= 65535:
        parser.error("--port must be between 1 and 65535")
    return arguments


def validate_init(
    parser: argparse.ArgumentParser, arguments: argparse.Namespace
) -> None:
    server_options = arguments.no_browser or arguments.port is not None
    if server_options and not arguments.pwa:
        parser.error("--no-browser and --port require init --pwa or ui")
    if arguments.global_scope and (
        arguments.languages
        or arguments.prepare_nuxt is not None
        or arguments.instructions
        or arguments.install_deps
        or arguments.package_manager
    ):
        parser.error(
            "--global detects languages automatically. Configure instructions, dependencies and Nuxt preparation per project."
        )
    if not arguments.pwa:
        return
    for name in (
        "non_interactive",
        "yes",
        "dry_run",
        "install_deps",
        "instructions",
        "package_manager",
        "analyzers",
        "languages",
        "profile",
    ):
        if getattr(arguments, name) not in (False, None):
            parser.error(f"--{name.replace('_', '-')} cannot be used with --pwa")
    if arguments.prepare_nuxt is not None:
        parser.error("Choose Nuxt preparation in the graphical installer")


def main() -> int:
    arguments = parse_arguments()
    try:
        return run_command(arguments)
    except OPERATION_ERRORS as exc:
        report_failure(arguments, exc)
        return 1


def run_command(arguments: argparse.Namespace) -> int:
    if arguments.cwd is not None and not arguments.cwd.is_dir():
        raise ValueError("--cwd must name an existing project directory")
    if arguments.command == "ui" or getattr(arguments, "pwa", False):
        return run_ui(arguments)
    if arguments.command == "doctor":
        return run_doctor(arguments)
    setup = importlib.import_module("codex_harness.setup_cli")
    run = setup.run_init if arguments.command == "init" else setup.run_policy
    return run(arguments)


def run_ui(arguments: argparse.Namespace) -> int:
    try:
        server = importlib.import_module("codex_harness.api.server")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            'Install the optional UI with python -m pip install "codex-harness[pwa]"'
        ) from exc
    mode = "global" if getattr(arguments, "global_scope", False) else arguments.command
    try:
        return server.serve(
            arguments.cwd,
            mode,
            arguments.port or 8765,
            arguments.no_browser,
        )
    except KeyboardInterrupt:
        return 0


def run_doctor(arguments: argparse.Namespace) -> int:
    service = importlib.import_module("codex_harness.doctor.service")
    report = service.HarnessDoctor().run(arguments.cwd.resolve())
    if arguments.json:
        print(json.dumps({**asdict(report), "result": report.status}))
    else:
        presentation = importlib.import_module("codex_harness.doctor.parsing")
        print(presentation.format_report(report))
    return report.exit_code


def report_failure(arguments: argparse.Namespace, error: Exception) -> None:
    message = f"{type(error).__name__}: {error}"
    if arguments.command != "doctor":
        print(f"{arguments.command}: {message}")
        return
    reason = (
        f"{message}. Reinstall Harness and check interpreter, "
        "configuration and state permissions."
    )
    if arguments.json:
        check = {"name": "Doctor", "status": "FAIL", "detail": reason}
        print(json.dumps({"result": "FAIL", "checks": [check]}))
        return
    print(f"Codex Harness Doctor\n\nDoctor           FAIL    {reason}\n\nResult: FAIL")
