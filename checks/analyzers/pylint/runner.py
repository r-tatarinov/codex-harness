import os
import subprocess
import sys

from ...config.schema import ToolConfig
from ..schema import SourceDocument


def run_check(document: SourceDocument, config: ToolConfig) -> str:
    result = subprocess.run(
        [*_command(config), str(document.path)],
        input=document.source,
        text=True,
        capture_output=True,
        cwd=document.working_directory,
        check=False,
        timeout=config.timeout_seconds,
    )
    error = result.stderr.strip()
    if not 0 <= result.returncode < 32:
        raise RuntimeError(error or f"Pylint failed with exit code {result.returncode}")
    if error:
        raise RuntimeError(f"Pylint returned unexpected stderr: {error}")
    return result.stdout


def _command(config: ToolConfig) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "pylint",
        "--output-format=json2",
        "--reports=n",
        "--score=n",
        "--persistent=n",
        "--from-stdin",
    ]
    if not config.use_project_config:
        command.append(f"--rcfile={os.devnull}")
    for key in ("enable", "disable"):
        values = config.rules.get(key, ())
        if values:
            command.append(f"--{key}={','.join(values)}")
    for name, value in config.options.items():
        command.append(f"--{name.replace('_', '-')}={value}")
    return command
