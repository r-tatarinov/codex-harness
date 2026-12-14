import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ...config.schema import ToolConfig
from ..deadline import AnalyzerDeadline
from ..schema import SourceDocument


def run_check(document: SourceDocument, config: ToolConfig) -> str:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pylint",
            "--output-format=json2",
            *_options(config),
            "--from-stdin",
            str(document.path),
        ],
        input=document.source,
        text=True,
        capture_output=True,
        cwd=document.working_directory,
        check=False,
        timeout=config.timeout_seconds,
    )
    return _output(result)


def run_project_check(
    documents: tuple[SourceDocument, ...], config: ToolConfig
) -> list[str]:
    deadline = AnalyzerDeadline(config)
    jobs = min(4, os.cpu_count() or 1, len(documents))
    groups: dict[Path, list[tuple[str, str]]] = {}
    for document in documents:
        sources = groups.setdefault(document.working_directory, [])
        sources.append((str(document.path), document.source))
    command = [
        sys.executable,
        "-X",
        "utf8",
        "-m",
        "codex_harness.checks.analyzers.pylint.project_runner",
    ]
    options = _options(config)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = [
            pool.submit(
                deadline.run,
                command,
                json.dumps([options, sources[offset::jobs]], ensure_ascii=False),
                root,
            )
            for root, sources in groups.items()
            for offset in range(min(jobs, len(sources)))
        ]
        return [_output(operation.result(), project=True) for operation in pending]


def _output(result: subprocess.CompletedProcess[str], *, project: bool = False) -> str:
    error = result.stderr.strip()
    accepted = (0,) if project else range(32)
    if result.returncode not in accepted:
        raise RuntimeError(error or f"Pylint failed with exit code {result.returncode}")
    if error:
        raise RuntimeError(f"Pylint returned unexpected stderr: {error}")
    return result.stdout


def _options(config: ToolConfig) -> list[str]:
    command = [
        "--reports=n",
        "--score=n",
        "--persistent=n",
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
