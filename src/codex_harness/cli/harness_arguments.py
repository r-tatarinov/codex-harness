import argparse
from pathlib import Path

from codex_harness import __version__


class HarnessArguments:
    def __init__(self) -> None:
        self.parser = argparse.ArgumentParser(prog="codex-harness")
        parser = self.parser
        parser.add_argument(
            "--version", "-V", action="version", version=f"codex-harness {__version__}"
        )
        subcommands = parser.add_subparsers(dest="command", required=True)
        self._add_desktop(subcommands)
        self._add_doctor(subcommands)
        self._add_init(subcommands)
        self._add_ui(subcommands)
        self._add_policy(subcommands)
        self._add_format(subcommands)

    def parse(self) -> argparse.Namespace:
        parser = self.parser
        arguments = parser.parse_args()
        if arguments.command == "doctor":
            self.validate_doctor(parser, arguments)
        if arguments.command == "init":
            self.validate_init(parser, arguments)
        if arguments.command == "ui":
            self.validate_ui(parser, arguments)
        port = getattr(arguments, "port", None)
        if port is not None and (not 1 <= port <= 65535):
            parser.error("--port must be between 1 and 65535")
        return arguments

    def _add_desktop(self, subcommands: argparse._SubParsersAction) -> None:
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

    def _add_doctor(self, subcommands: argparse._SubParsersAction) -> None:
        doctor = subcommands.add_parser(
            "doctor", help="Inspect installation and safely exercise both hooks"
        )
        self.configure_doctor(doctor)

    def _add_format(self, subcommands: argparse._SubParsersAction) -> None:
        formatter = subcommands.add_parser(
            "format", help="Preview or apply formatting with the enabled Harness tools"
        )
        formatter.add_argument("--cwd", type=Path, default=Path.cwd())
        formatter.add_argument("--write", action="store_true", help="Apply the changes")
        formatter.add_argument("paths", type=Path, nargs="+")

    def _add_init(self, subcommands: argparse._SubParsersAction) -> None:
        initialize = subcommands.add_parser(
            "init", help="Preview and initialize a project"
        )
        initialize.add_argument("--cwd", type=Path, default=Path.cwd())
        initialize.set_defaults(json=False)
        self.configure_init(initialize)

    def _add_ui(self, subcommands: argparse._SubParsersAction) -> None:
        ui = subcommands.add_parser("ui", help="Open the local Harness dashboard")
        ui.add_argument("--cwd", type=Path, help="Open a specific project directory")
        self.configure_server(ui)
        operations = ui.add_mutually_exclusive_group()
        operations.add_argument(
            "--background",
            action="store_true",
            help="Start or reopen the desktop panel",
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
        ui.add_argument(
            "--background-child", action="store_true", help=argparse.SUPPRESS
        )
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

    def _add_policy(self, subcommands: argparse._SubParsersAction) -> None:
        policy = subcommands.add_parser(
            "policy", help="Inspect or explicitly approve a project policy"
        )
        policy.add_argument("--cwd", type=Path, default=Path.cwd())
        policy.add_argument("--approve")
        policy.set_defaults(json=False)

    def configure_init(self, parser: argparse.ArgumentParser) -> None:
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
        self.configure_server(parser)

    def configure_server(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--port", type=int, help="Local port (default 8765)")
        parser.add_argument(
            "--no-browser", action="store_true", help="Print the local connection URL"
        )

    def configure_doctor(self, parser: argparse.ArgumentParser) -> None:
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

    def validate_doctor(
        self, parser: argparse.ArgumentParser, arguments: argparse.Namespace
    ) -> None:
        if (arguments.yes or arguments.dry_run or arguments.package_manager) and (
            not arguments.fix
        ):
            parser.error("--yes, --dry-run and --package-manager require doctor --fix")
        if arguments.fix and arguments.json:
            parser.error(
                "Use doctor --fix --dry-run to review a repair plan; --json is diagnostic only"
            )

    def validate_ui(
        self, parser: argparse.ArgumentParser, arguments: argparse.Namespace
    ) -> None:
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
        self, parser: argparse.ArgumentParser, arguments: argparse.Namespace
    ) -> None:
        server_options = arguments.no_browser or arguments.port is not None
        if server_options and (not arguments.pwa):
            parser.error("--no-browser and --port require init --pwa or ui")
        if arguments.global_scope and (
            arguments.prepare_nuxt is not None or arguments.package_manager
        ):
            parser.error("Choose a package manager and Nuxt preparation per project.")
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
