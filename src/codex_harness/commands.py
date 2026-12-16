import argparse
import importlib
import json
from dataclasses import asdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .doctor.service import HarnessDoctor


class HarnessCommand:
    def __init__(self, arguments: argparse.Namespace) -> None:
        self.arguments = arguments

    def run(self) -> int:
        if self.arguments.cwd is not None and (not self.arguments.cwd.is_dir()):
            raise ValueError("--cwd must name an existing project directory")
        if self.arguments.command == "ui" or getattr(self.arguments, "pwa", False):
            panel = importlib.import_module("codex_harness.panel_command")
            command = panel.PanelCommand(self.arguments)
            return command.run()
        if self.arguments.command == "doctor" and not self.arguments.fix:
            service = importlib.import_module("codex_harness.doctor.service")
            return self.run_doctor(service.HarnessDoctor())
        if self.arguments.command == "desktop-setup":
            desktop_setup = importlib.import_module("codex_harness.desktop_setup_cli")
            return desktop_setup.run(self.arguments)
        if self.arguments.command == "format":
            formatting = importlib.import_module("codex_harness.formatting_cli")
            command = formatting.FormattingCommand(self.arguments)
            return command.run()
        setup = importlib.import_module("codex_harness.setup_cli")
        runner = setup.SetupCommand(self.arguments)
        if self.arguments.command == "doctor":
            return runner.run_repair()
        run = runner.run_init if self.arguments.command == "init" else runner.run_policy
        return run()

    def run_doctor(self, doctor: "HarnessDoctor") -> int:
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
