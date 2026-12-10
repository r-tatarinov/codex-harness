import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

from .parsing import parse_output
from .schema import RuffFinding


def command() -> tuple[str, ...]:
    if importlib.util.find_spec("ruff") is not None:
        return (sys.executable, "-m", "ruff")
    executable = shutil.which("ruff")
    return (executable,) if executable else ()


def run_check(
    source: str,
    path: Path,
    options: tuple[str, ...] = (),
    timeout: int = 10,
    cwd: Path | None = None,
) -> list[RuffFinding]:
    path = path.resolve()
    executable = command()
    if not executable:
        raise FileNotFoundError("Ruff Python module or executable is required")
    result = subprocess.run(
        [
            *executable,
            "check",
            *options,
            "--output-format",
            "json",
            "--stdin-filename",
            str(path),
            "-",
        ],
        input=source,
        text=True,
        capture_output=True,
        cwd=cwd or path.parent,
        check=False,
        timeout=timeout,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(
            result.stderr.strip() or f"Ruff failed with exit code {result.returncode}"
        )
    return parse_output(result.stdout, result.returncode, path)
