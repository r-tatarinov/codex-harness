import json
import os
import subprocess
import sys
import tempfile

from ...config.schema import ToolConfig
from ..deadline import AnalyzerDeadline
from ..schema import SourceDocument
from .configuration import NEGATIVE_FLAGS
from .parsing import parse_messages


def run_check(document: SourceDocument, config: ToolConfig) -> list[dict]:
    path = str(document.path)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=document.path.suffix, delete_on_close=False
    ) as shadow:
        shadow.write(document.source)
        shadow.close()
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "mypy",
                *_options(config),
                "--shadow-file",
                path,
                shadow.name,
                path,
            ],
            text=True,
            capture_output=True,
            cwd=document.working_directory,
            check=False,
            timeout=config.timeout_seconds,
        )
    return _output(result)


def run_project_check(
    documents: tuple[SourceDocument, ...], config: ToolConfig
) -> list[dict]:
    deadline = AnalyzerDeadline(config)
    options = [*_options(config), f"--cache-dir={os.devnull}", "--num-workers=0"]
    paths = [str(document.path) for document in documents]
    root = documents[0].working_directory
    command = [
        sys.executable,
        "-X",
        "utf8",
        "-c",
        "import json,sys; from mypy.main import main; main(args=json.load(sys.stdin))",
    ]
    result = deadline.run(command, json.dumps([*options, "--", *paths]), root)
    if result.returncode == 2 and "Duplicate module named " in result.stdout:
        arguments = [*options, "--explicit-package-bases", "--", *paths]
        result = deadline.run(command, json.dumps(arguments), root)
    return _output(result)


def _output(result: subprocess.CompletedProcess[str]) -> list[dict]:
    error = result.stderr.strip()
    if result.returncode not in (0, 1, 2):
        raise RuntimeError(
            error
            or result.stdout.strip()
            or f"MyPy failed with exit code {result.returncode}"
        )
    if error:
        raise RuntimeError(f"MyPy returned unexpected stderr: {error}")
    messages = parse_messages(result.stdout)
    if result.returncode and not messages:
        raise RuntimeError("MyPy failed without diagnostics")
    if result.returncode == 2 and any(
        item.get("code") != "syntax" for item in messages
    ):
        raise RuntimeError(result.stdout.strip())
    return messages


def _options(config: ToolConfig) -> list[str]:
    command = [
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
