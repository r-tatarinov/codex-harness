import json
import os
import subprocess
import sys

from ...config.schema import ToolConfig
from ..deadline import AnalyzerDeadline
from ..schema import SourceDocument
from .parsing import BlackParser


class BlackProcess:
    def __init__(self, config: ToolConfig) -> None:
        self.config = config
        self.parser = BlackParser()

    def run_check(self, document: SourceDocument) -> dict[str, list[int] | None]:
        path = str(document.path)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "black",
                "--check",
                "--quiet",
                *self._options(),
                "--stdin-filename",
                path,
                "-",
            ],
            input=document.source,
            text=True,
            capture_output=True,
            cwd=document.working_directory,
            check=False,
            timeout=self.config.timeout_seconds,
        )
        if result.returncode == 1 and (not result.stderr.strip()):
            return {path: None}
        findings = self.parser.parse(result.stderr, result.returncode)
        if findings.keys() - {path}:
            raise RuntimeError("Black reported an unrequested file")
        return findings

    def run_project_check(
        self, documents: tuple[SourceDocument, ...]
    ) -> dict[str, list[int] | None]:
        deadline = AnalyzerDeadline(self.config)
        paths = [str(document.path) for document in documents]
        result = deadline.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "codex_harness.checks.analyzers.black.project_runner",
            ],
            json.dumps([self._options(), paths]),
            documents[0].working_directory,
        )
        if result.returncode or result.stderr.strip():
            raise RuntimeError(result.stderr.strip() or "Black project check failed")
        findings = json.loads(result.stdout)
        if not isinstance(findings, dict) or findings.keys() - set(paths):
            raise RuntimeError("Black reported a malformed or unrequested file")
        return {path: findings[path] for path in paths if path in findings}

    def _options(self) -> list[str]:
        command: list[str] = []
        if not self.config.use_project_config:
            command.extend(("--config", os.devnull))
        if "line_length" in self.config.options:
            command.append(f"--line-length={self.config.options['line_length']}")
        targets = self.config.options.get("target_version")
        if isinstance(targets, tuple):
            command.extend(f"--target-version={target}" for target in targets)
        command.extend(
            (
                f"--{name.replace('_', '-')}"
                for name, value in self.config.options.items()
                if value is True
            )
        )
        return command
