import argparse
import importlib
import json
import subprocess
from dataclasses import asdict
from pathlib import Path

from .setup_cli import configure_init, run_init, run_policy


def main() -> int:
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
    policy = subcommands.add_parser(
        "policy", help="Inspect or explicitly approve a project policy"
    )
    policy.add_argument("--cwd", type=Path, default=Path.cwd())
    policy.add_argument("--approve")
    policy.set_defaults(json=False)
    arguments = parser.parse_args()
    try:
        if not arguments.cwd.is_dir():
            raise ValueError("--cwd must name an existing project directory")
        if arguments.command == "init":
            return run_init(arguments)
        if arguments.command == "policy":
            return run_policy(arguments)
        service = importlib.import_module("codex_harness.doctor.service")
        presentation = importlib.import_module("codex_harness.doctor.parsing")
        report = service.HarnessDoctor().run(arguments.cwd.resolve())
        output = (
            json.dumps({**asdict(report), "result": report.status})
            if arguments.json
            else presentation.format_report(report)
        )
        print(output)
        return report.exit_code
    except (
        ImportError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as exc:
        if arguments.command != "doctor":
            print(f"{arguments.command}: {type(exc).__name__}: {exc}")
            return 1
        reason = f"{type(exc).__name__}: {exc}. Reinstall Harness and check interpreter, configuration and state permissions."
        if arguments.json:
            print(
                json.dumps(
                    {
                        "result": "FAIL",
                        "checks": [
                            {"name": "Doctor", "status": "FAIL", "detail": reason}
                        ],
                    }
                )
            )
        else:
            print(
                f"Codex Harness Doctor\n\nDoctor           FAIL    {reason}\n\nResult: FAIL"
            )
        return 1
