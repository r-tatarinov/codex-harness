import subprocess
import sys
import tempfile

from ...config.schema import ToolConfig
from ..schema import SourceDocument
from .configuration import NEGATIVE_FLAGS


def run_check(document: SourceDocument, config: ToolConfig) -> str:
    path = str(document.path)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=document.path.suffix, delete_on_close=False
    ) as shadow:
        shadow.write(document.source)
        shadow.close()
        result = subprocess.run(
            [*_command(config), "--shadow-file", path, shadow.name, path],
            text=True,
            capture_output=True,
            cwd=document.working_directory,
            check=False,
            timeout=config.timeout_seconds,
        )
    error = result.stderr.strip()
    if result.returncode not in (0, 1):
        raise RuntimeError(
            error
            or result.stdout.strip()
            or f"MyPy failed with exit code {result.returncode}"
        )
    if error:
        raise RuntimeError(f"MyPy returned unexpected stderr: {error}")
    if result.returncode and not result.stdout.strip():
        raise RuntimeError("MyPy failed without diagnostics")
    return result.stdout


def _command(config: ToolConfig) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "mypy",
        "--output=json",
        "--show-error-codes",
        "--no-error-summary",
        "--no-pretty",
        "--no-color-output",
        "--no-incremental",
    ]
    if not config.use_project_config:
        command.append("--config-file=")
    for key, codes in config.rules.items():
        command.extend(f"--{key.replace('_', '-')}={code}" for code in codes)
    for name, value in config.options.items():
        flag = f"--{name.replace('_', '-')}"
        if value is not False:
            command.append(flag if value is True else f"{flag}={value}")
        elif name in NEGATIVE_FLAGS:
            command.append(NEGATIVE_FLAGS[name])
    return command
