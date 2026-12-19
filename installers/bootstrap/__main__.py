import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from desktop_install import DesktopInstall
from locking import FileLock
from python_installations import PythonInstallations
from storage import AtomicFile


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install or update the Harness desktop integration"
    )
    parser.add_argument("--python")
    parser.add_argument("--frontend-tools", action="store_true")
    parser.add_argument("--port", type=int)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--plan-output", type=Path)
    parser.add_argument("--approve-plan", type=Path)
    parser.add_argument("--yes", action="store_true")
    options = parser.parse_args()
    if options.port is not None and not 1 <= options.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if options.plan_output is not None and not options.preview:
        parser.error("--plan-output requires --preview")
    if options.plan_output is not None and (
        not options.plan_output.name.startswith("harness-install-plan")
        or not options.plan_output.parent.resolve().is_relative_to(
            Path(tempfile.gettempdir()).resolve()
        )
    ):
        parser.error(
            "--plan-output must be a harness-install-plan file in temporary storage"
        )
    try:
        installer = DesktopInstall(
            Path(sys.argv[0]), PythonInstallations(options.python)
        )
        if not (options.preview or options.yes or options.frontend_tools):
            options.frontend_tools = input(
                "Include shared JS/TS/Vue tools? This downloads upstream npm packages under their licenses and requires existing Node/npm. [y/N] "
            ).strip().lower() in {"y", "yes"}
        values = installer.plan(options.frontend_tools, options.port)
        plan = json.dumps(values, indent=2)
        print(plan, flush=True)
        if options.plan_output is not None:
            AtomicFile(options.plan_output).write_text(plan + "\n")
        if options.preview:
            return 0
        if (
            options.approve_plan is not None
            and json.loads(options.approve_plan.read_text(encoding="utf-8")) != values
        ):
            raise ValueError("The reviewed desktop plan is stale; inspect it again")
        if not options.yes and input(
            "Apply this desktop update? [y/N] "
        ).strip().lower() not in {"y", "yes"}:
            print("No changes applied")
            return 0
        state = Path.home() / ".codex/harness"
        state.mkdir(parents=True, exist_ok=True)
        with FileLock(state / "desktop-update.lock").held(blocking=False):
            installer.apply(options.frontend_tools, values["port"])
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Desktop installation failed: {error}", file=sys.stderr)
        return 1


raise SystemExit(main())
