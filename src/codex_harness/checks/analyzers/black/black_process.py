import json
import os
import sys

from codex_harness.checks.analyzers.analyzer_deadline import AnalyzerDeadline
from codex_harness.checks.analyzers.analyzer_process import AnalyzerProcess
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.config.tool_config import ToolConfig

from .black_parser import BlackParser


class BlackProcess:
    ANALYZER_DEADLINE = AnalyzerDeadline
    BLACK_PARSER = BlackParser
    PROCESS = AnalyzerProcess

    def __init__(self, config: ToolConfig) -> None:
        self.config = config
        self._process = self.PROCESS()
        self.parser = self.BLACK_PARSER()

    def run_check(self, document: SourceDocument) -> dict[str, list[int] | None]:
        path = str(document.path)
        result = self._process.run(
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
            payload=document.source,
            root=document.working_directory,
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
        process = self.PROCESS(pooled=len(documents) > 1)
        deadline = self.ANALYZER_DEADLINE(self.config, process)
        paths = [str(document.path) for document in documents]
        result = deadline.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "codex_harness.checks.analyzers.black.project_runner",
            ],
            json.dumps([self._options(), paths, process.slots.workers]),
            documents[0].working_directory,
        )
        if result.returncode or result.stderr.strip():
            raise RuntimeError(result.stderr.strip() or "Black project check failed")
        findings = json.loads(result.stdout)
        if not isinstance(findings, dict) or findings.keys() - set(paths):
            raise RuntimeError("Black reported a malformed or unrequested file")
        return {path: findings[path] for path in paths if path in findings}

    def format_documents(self, documents: tuple[SourceDocument, ...]) -> dict[str, str]:
        process = self.PROCESS(pooled=len(documents) > 1)
        result = process.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "codex_harness.checks.analyzers.black.format_runner",
            ],
            json.dumps(
                [
                    self._options(),
                    [(str(document.path), document.source) for document in documents],
                    process.slots.workers,
                ]
            ),
            documents[0].working_directory,
            self.config.timeout_seconds,
        )
        if result.returncode or result.stderr.strip():
            raise RuntimeError(result.stderr.strip() or "Black formatting failed")
        formatted = json.loads(result.stdout)
        paths = {str(document.path) for document in documents}
        if (
            not isinstance(formatted, dict)
            or formatted.keys() - paths
            or not all(isinstance(source, str) for source in formatted.values())
        ):
            raise RuntimeError("Black returned malformed formatted sources")
        return formatted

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
