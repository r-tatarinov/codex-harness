import argparse
import json
from dataclasses import asdict

from codex_harness.doctor.harness_doctor import HarnessDoctor

from .desktop_setup_cli import run as setup_desktop
from .formatting_command import FormattingCommand
from .panel_command import PanelCommand
from .setup_command import SetupCommand


class HarnessCommand:
    PANEL = PanelCommand
    DOCTOR = HarnessDoctor
    FORMAT = FormattingCommand
    SETUP = SetupCommand

    def __init__(self, arguments: argparse.Namespace) -> None:
        self.arguments = arguments

    def run(self) -> int:
        args = self.arguments
        if args.cwd is not None and not args.cwd.is_dir():
            raise ValueError("--cwd must name an existing project directory")
        if args.command == "ui" or getattr(args, "pwa", False):
            return self.PANEL(args).run()
        if args.command == "doctor" and not args.fix:
            return self.run_doctor(self.DOCTOR())
        if args.command == "desktop-setup":
            return setup_desktop(args)
        if args.command == "format":
            return self.FORMAT(args).run()
        setup = self.SETUP(args)
        if args.command == "doctor":
            return setup.run_repair()
        if args.command == "init":
            return setup.run_init()
        return setup.run_policy()

    def run_doctor(self, doctor: HarnessDoctor) -> int:
        report = doctor.run(self.arguments.cwd.resolve())
        if self.arguments.json:
            print(json.dumps({**asdict(report), "result": report.status}))
        else:
            print(report.render())
        return report.exit_code

    def report_failure(self, error: Exception) -> None:
        message = f"{type(error).__name__}: {error}"
        if self.arguments.command != "doctor":
            print(f"{self.arguments.command}: {message}")
            return
        if self.arguments.fix:
            print(f"doctor --fix: {message}")
            return
        reason = f"{message}. Reinstall Harness and check interpreter, configuration and state permissions."
        if self.arguments.json:
            check = {"name": "Doctor", "status": "FAIL", "detail": reason}
            print(json.dumps({"result": "FAIL", "checks": [check]}))
            return
        print(
            f"Codex Harness Doctor\n\nDoctor           FAIL    {reason}\n\nResult: FAIL"
        )
