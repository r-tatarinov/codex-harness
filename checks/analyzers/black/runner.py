import os
import subprocess
import sys

from ...config.schema import ToolConfig
from ..schema import SourceDocument


def run_check(document: SourceDocument, config: ToolConfig) -> bool:
    result = subprocess.run(
        [*_command(config), "--stdin-filename", str(document.path), "-"],
        input=document.source,
        text=True,
        capture_output=True,
        cwd=document.working_directory,
        check=False,
        timeout=config.timeout_seconds,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(
            result.stderr.strip() or f"Black failed with exit code {result.returncode}"
        )
    return result.returncode == 1


def _command(config: ToolConfig) -> list[str]:
    command = [sys.executable, "-m", "black", "--check", "--quiet"]
    if not config.use_project_config:
        command.extend(("--config", os.devnull))
    if "line_length" in config.options:
        command.append(f"--line-length={config.options['line_length']}")
    targets = config.options.get("target_version")
    if isinstance(targets, tuple):
        command.extend(f"--target-version={target}" for target in targets)
    command.extend(
        f"--{name.replace('_', '-')}"
        for name, value in config.options.items()
        if value is True
    )
    return command
