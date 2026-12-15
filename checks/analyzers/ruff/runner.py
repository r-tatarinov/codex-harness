import importlib.util
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator

from ..schema import SourceDocument
from .parsing import RuffParser
from .schema import RuffFinding


class RuffProcess:
    def __init__(self) -> None:
        self._command = self.executable()
        self.parser = RuffParser()

    def project_batches(
        self, documents: tuple[SourceDocument, ...]
    ) -> Iterator[tuple[SourceDocument, ...]]:
        group: list[SourceDocument] = []
        size = 0
        for document in documents:
            length = len(os.fsencode(document.path)) + 3
            if group and size + length > 16384:
                yield tuple(group)
                group = []
                size = 0
            group.append(document)
            size += length
        if group:
            yield tuple(group)

    def run_check(
        self, document: SourceDocument, options: tuple[str, ...] = (), timeout: int = 10
    ) -> list[RuffFinding]:
        if not self._command:
            raise FileNotFoundError("Ruff Python module or executable is required")
        result = subprocess.run(
            [
                *self._command,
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
                result.stderr.strip()
                or f"Ruff failed with exit code {result.returncode}"
            )
        return self.parser.parse(result.stdout, result.returncode, document.path)

    def run_project_check(
        self,
        documents: tuple[SourceDocument, ...],
        options: tuple[str, ...],
        timeout: float,
    ) -> list[RuffFinding]:
        if not self._command:
            raise FileNotFoundError("Ruff Python module or executable is required")
        result = subprocess.run(
            [
                *self._command,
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
        findings = self.parser.parse(result.stdout, result.returncode, None)
        paths = {str(document.path) for document in documents}
        if any(finding.path not in paths for finding in findings):
            raise RuntimeError("Ruff reported an unrequested file")
        return findings

    @staticmethod
    def executable() -> tuple[str, ...]:
        if importlib.util.find_spec("ruff") is not None:
            return (sys.executable, "-m", "ruff")
        executable = shutil.which("ruff")
        return (executable,) if executable else ()
