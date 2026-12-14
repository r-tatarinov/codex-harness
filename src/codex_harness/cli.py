import argparse
import importlib
import json
import time
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .errors import OPERATION_ERRORS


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
    parser.add_argument(
        "--install-deps",
        action="store_true",
        help="Install missing project dependencies, or shared Harness tools with --global",
    )
    parser.add_argument("--instructions", choices=["keep"], help=argparse.SUPPRESS)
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


def configure_doctor(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--fix", action="store_true", help="Review and repair project setup"
    )
    parser.add_argument(
        "--yes", action="store_true", help="Approve the displayed repair plan"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview repairs without changes"
    )
    parser.add_argument("--package-manager", choices=["npm", "pnpm", "yarn"])


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="codex-harness")
    parser.add_argument(
        "--version", "-V", action="version", version=f"codex-harness {__version__}"
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    desktop_setup = subcommands.add_parser(
        "desktop-setup", help="Complete a desktop installer update"
    )
    desktop_setup.set_defaults(cwd=None)
    desktop_setup.add_argument(
        "--frontend-tools",
        action="store_true",
        help="Approve installation of shared upstream frontend tools",
    )
    desktop_setup.add_argument("--yes", action="store_true")
    desktop_setup.add_argument("--dry-run", action="store_true")
    desktop_setup.add_argument("--port", type=int)
    doctor = subcommands.add_parser(
        "doctor", help="Inspect installation and safely exercise both hooks"
    )
    configure_doctor(doctor)
    initialize = subcommands.add_parser("init", help="Preview and initialize a project")
    initialize.add_argument("--cwd", type=Path, default=Path.cwd())
    initialize.set_defaults(json=False)
    configure_init(initialize)
    ui = subcommands.add_parser("ui", help="Open the local Harness dashboard")
    ui.add_argument("--cwd", type=Path, help="Open a specific project directory")
    configure_server(ui)
    operations = ui.add_mutually_exclusive_group()
    operations.add_argument(
        "--background", action="store_true", help="Start or reopen the desktop panel"
    )
    operations.add_argument(
        "--stop", action="store_true", help="Stop only the panel backend"
    )
    operations.add_argument(
        "--install-app", action="store_true", help="Install a user desktop launcher"
    )
    operations.add_argument(
        "--uninstall-app",
        action="store_true",
        help="Remove the Harness desktop launcher",
    )
    ui.add_argument("--background-child", action="store_true", help=argparse.SUPPRESS)
    ui.add_argument(
        "--activation-listener", action="store_true", help=argparse.SUPPRESS
    )
    operations.add_argument(
        "--disable-autostart",
        action="store_true",
        help="Disable panel activation at login",
    )
    operations.add_argument(
        "--enable-autostart",
        action="store_true",
        help="Enable panel activation at login",
    )
    policy = subcommands.add_parser(
        "policy", help="Inspect or explicitly approve a project policy"
    )
    policy.add_argument("--cwd", type=Path, default=Path.cwd())
    policy.add_argument("--approve")
    policy.set_defaults(json=False)
    arguments = parser.parse_args()
    if arguments.command == "doctor":
        validate_doctor(parser, arguments)
    if arguments.command == "init":
        validate_init(parser, arguments)
    if arguments.command == "ui":
        validate_ui(parser, arguments)
    port = getattr(arguments, "port", None)
    if port is not None and not 1 <= port <= 65535:
        parser.error("--port must be between 1 and 65535")
    return arguments


def validate_doctor(
    parser: argparse.ArgumentParser, arguments: argparse.Namespace
) -> None:
    if (
        arguments.yes or arguments.dry_run or arguments.package_manager
    ) and not arguments.fix:
        parser.error("--yes, --dry-run and --package-manager require doctor --fix")
    if arguments.fix and arguments.json:
        parser.error(
            "Use doctor --fix --dry-run to review a repair plan; --json is diagnostic only"
        )


def validate_ui(parser: argparse.ArgumentParser, arguments: argparse.Namespace) -> None:
    if (
        arguments.stop
        or arguments.install_app
        or arguments.uninstall_app
        or arguments.enable_autostart
        or arguments.disable_autostart
    ) and (arguments.cwd is not None or arguments.no_browser):
        parser.error("--cwd and --no-browser apply to launching the panel")
    if arguments.background_child and arguments.activation_listener:
        parser.error("Invalid internal panel launch")
    if (arguments.background_child or arguments.activation_listener) and (
        arguments.background
        or arguments.stop
        or arguments.install_app
        or arguments.uninstall_app
        or arguments.enable_autostart
        or arguments.disable_autostart
    ):
        parser.error("Invalid internal panel launch")


def validate_init(
    parser: argparse.ArgumentParser, arguments: argparse.Namespace
) -> None:
    server_options = arguments.no_browser or arguments.port is not None
    if server_options and not arguments.pwa:
        parser.error("--no-browser and --port require init --pwa or ui")
    if arguments.global_scope and (
        arguments.languages
        or arguments.prepare_nuxt is not None
        or arguments.package_manager
    ):
        parser.error(
            "--global detects languages automatically. Choose a package manager and Nuxt preparation per project."
        )
    if not arguments.pwa:
        return
    for name in (
        "non_interactive",
        "yes",
        "dry_run",
        "install_deps",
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
    if arguments.command == "desktop-setup":
        desktop_setup = importlib.import_module("codex_harness.desktop_setup_cli")
        return desktop_setup.run(arguments)
    setup = importlib.import_module("codex_harness.setup_cli")
    run = setup.run_init if arguments.command == "init" else setup.run_policy
    return run(arguments)


def run_ui(arguments: argparse.Namespace) -> int:
    startup = importlib.import_module("codex_harness.startup")
    arguments.port = startup.PanelStartup(arguments.port).port
    if arguments.command == "ui" and (
        arguments.stop or arguments.uninstall_app or arguments.disable_autostart
    ):
        return run_panel_action(arguments)
    if getattr(arguments, "activation_listener", False):
        activation = importlib.import_module("codex_harness.activation")
        activation.ActivationListener(arguments.port).run()
        return 0
    try:
        server = importlib.import_module("codex_harness.api.server")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            'Install the optional UI with python -m pip install "codex-harness[pwa]"'
        ) from exc
    mode = "global" if getattr(arguments, "global_scope", False) else arguments.command
    if arguments.command == "ui" and (
        arguments.install_app or arguments.background or arguments.enable_autostart
    ):
        return run_panel_action(arguments)
    if not getattr(arguments, "background_child", False):
        return run_foreground_panel(arguments, mode)
    try:
        panel = server.PanelServer(
            arguments.cwd,
            mode,
            arguments.port,
        )
        return panel.run(
            no_browser=arguments.no_browser,
            background_child=getattr(arguments, "background_child", False),
        )
    except KeyboardInterrupt:
        return 0


def run_foreground_panel(arguments: argparse.Namespace, mode: str) -> int:
    client = importlib.import_module("codex_harness.ui_client")
    browser = importlib.import_module("codex_harness.ui_browser")
    panel = client.PanelClient(arguments.port)
    url = panel.start(arguments.cwd, no_browser=arguments.no_browser, mode=mode)
    if not arguments.no_browser and not browser.PanelBrowser().open(url):
        print(f"Open this private link in a local browser: {url}")
    print(
        f"Codex Harness · http://127.0.0.1:{panel.port}/ · Ctrl+C to stop", flush=True
    )
    try:
        while panel.record.path.exists():
            time.sleep(0.5)
    except KeyboardInterrupt:
        panel.stop()
    return 0


def run_panel_action(arguments: argparse.Namespace) -> int:
    if arguments.enable_autostart or arguments.disable_autostart:
        startup = importlib.import_module("codex_harness.startup")
        startup.PanelStartup(arguments.port).set_enabled(arguments.enable_autostart)
        print(
            "Panel activation enabled"
            if arguments.enable_autostart
            else "Panel activation disabled"
        )
        return 0
    if arguments.install_app or arguments.uninstall_app:
        desktop = importlib.import_module("codex_harness.desktop")
        launcher = desktop.DesktopLauncher(arguments.port)
        path = launcher.uninstall() if arguments.uninstall_app else launcher.install()
        print(f"Desktop launcher: {path}")
        return 0
    client = importlib.import_module("codex_harness.ui_client")
    panel = client.PanelClient(arguments.port)
    if arguments.stop:
        panel.stop()
        print("Panel stopped. Codex hooks remain active.")
        return 0
    url = panel.start(arguments.cwd, no_browser=arguments.no_browser)
    if not arguments.no_browser:
        browser = importlib.import_module("codex_harness.ui_browser")
        if not browser.PanelBrowser().open(url, app_window=True):
            print(f"Open this private link in a local browser: {url}")
    return 0


def run_doctor(arguments: argparse.Namespace) -> int:
    if arguments.fix:
        setup = importlib.import_module("codex_harness.setup_cli")
        return setup.run_repair(arguments)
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
    if arguments.fix:
        print(f"doctor --fix: {message}")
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
