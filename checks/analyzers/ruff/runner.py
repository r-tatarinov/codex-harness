import importlib.util
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator

from ..schema import SourceDocument
from .parsing import parse_output
from .schema import RuffFinding


def project_batches(
    documents: tuple[SourceDocument, ...],
) -> Iterator[tuple[SourceDocument, ...]]:
    group: list[SourceDocument] = []
    size = 0
    for document in documents:
        length = len(os.fsencode(document.path)) + 3
        if group and size + length > 16_384:
            yield tuple(group)
            group = []
            size = 0
        group.append(document)
        size += length
    if group:
        yield tuple(group)


def command() -> tuple[str, ...]:
    if importlib.util.find_spec("ruff") is not None:
        return (sys.executable, "-m", "ruff")
    executable = shutil.which("ruff")
    return (executable,) if executable else ()


def run_check(
    document: SourceDocument,
    options: tuple[str, ...] = (),
    timeout: int = 10,
) -> list[RuffFinding]:
    executable = command()
    if not executable:
        raise FileNotFoundError("Ruff Python module or executable is required")
    result = subprocess.run(
        [
            *executable,
            "check",
            *options,
            "--no-fix",
            "--no-fix-only",
            "--output-format",
            "json",
            "--stdin-filename",
            str(document.path),
            "-",
        ],
        input=document.source,
        text=True,
        capture_output=True,
        cwd=document.working_directory,
        check=False,
        timeout=timeout,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(
            result.stderr.strip() or f"Ruff failed with exit code {result.returncode}"
        )
    return parse_output(result.stdout, result.returncode, document.path)


def run_project_check(
    documents: tuple[SourceDocument, ...], options: tuple[str, ...], timeout: float
) -> list[RuffFinding]:
    executable = command()
    if not executable:
        raise FileNotFoundError("Ruff Python module or executable is required")
    result = subprocess.run(
        [
            *executable,
            "check",
            *options,
            "--no-fix",
            "--no-fix-only",
            "--no-cache",
            "--output-format=json",
            "--",
            *(str(document.path) for document in documents),
        ],
        text=True,
        capture_output=True,
        cwd=documents[0].working_directory,
        check=False,
        timeout=timeout,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr.strip() or "Ruff project check failed")
    findings = parse_output(result.stdout, result.returncode, None)
    paths = {str(document.path) for document in documents}
    if any(finding.path not in paths for finding in findings):
        raise RuntimeError("Ruff reported an unrequested file")
    return findings
