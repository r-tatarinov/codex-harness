import json
import subprocess
import sys

from codex_harness.checks.analyzers.analyzer_process import AnalyzerProcess
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig

from .flake8_finding import Flake8Finding
from .flake8_parser import Flake8Parser


class Flake8Process:
    FLAKE8_PARSER = Flake8Parser
    PROCESS = AnalyzerProcess

    def __init__(self, config: ToolConfig) -> None:
        self.config = config
        self._process = self.PROCESS()
        self.parser = self.FLAKE8_PARSER()

    def run_regular_check(self, document: SourceDocument) -> list[ToolFinding]:
        selected = [
            code for code in self.config.rules.get("select", ()) if code != "CFQ001"
        ]
        if not selected:
            return []
        options = self._regular_options(selected)
        result = self._execute(document, options, self.config.timeout_seconds)
        return self.parser.parse_regular_output(
            result.stdout, result.returncode, document.path
        )

    def run_metric_check(self, document: SourceDocument) -> list[Flake8Finding]:
        options = self._metric_options()
        result = self._execute(document, options, self.config.timeout_seconds)
        return self.parser.parse_metric_output(
            result.stdout, result.returncode, document.path
        )

    def _metric_options(self) -> list[str]:
        return [
            "--isolated",
            "--require-plugins",
            "flake8-functions",
            "--disable-noqa",
            "--select",
            "CFQ001",
            "--max-function-length",
            str(self.config.limits["CFQ001"]),
        ]

    def run_project_check(
        self, documents: tuple[SourceDocument, ...], timeout: float, *, metric: bool
    ) -> dict[str, str]:
        selected = [
            code for code in self.config.rules.get("select", ()) if code != "CFQ001"
        ]
        if not metric and (not selected):
            return {}
        payload: object
        if metric:
            command = [
                sys.executable,
                "-m",
                "codex_harness.checks.analyzers.flake8.metric_runner",
            ]
            payload = {
                "limit": self.config.limits["CFQ001"],
                "documents": [
                    {"path": str(document.path), "source": document.source}
                    for document in documents
                ],
            }
        else:
            command = [
                sys.executable,
                "-c",
                "import json,sys; from flake8.main.cli import main; raise SystemExit(main(json.load(sys.stdin)))",
            ]
            payload = [
                *self._regular_options(selected),
                "--jobs=1",
                "--format",
                self.parser.PROJECT_FORMAT,
                "--",
                *(str(document.path) for document in documents),
            ]
        try:
            result = self._process.run(
                command,
                payload=json.dumps(payload),
                root=documents[0].working_directory,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(
                f"Flake8 project check exceeded its {self.config.timeout_seconds}s budget; no complete result is available"
            ) from exc
        if result.returncode not in (0, 1) or result.stderr.strip():
            raise RuntimeError(result.stderr.strip() or "Flake8 project check failed")
        return self.parser.project_output(result.stdout, result.returncode, documents)

    def _regular_options(self, selected: list[str]) -> list[str]:
        options: list[str] = []
        if not self.config.use_project_config:
            options.append("--isolated")
        if self.config.plugins:
            options.extend(("--require-plugins", ",".join(self.config.plugins)))
        options.extend(("--select", ",".join(selected)))
        ignored = self.config.rules.get("ignore", ())
        if ignored:
            options.extend(("--ignore", ",".join(ignored)))
        for name, value in self.config.options.items():
            options.append(f"--{name.replace('_', '-')}={value}")
        return options

    def _execute(
        self, document: SourceDocument, options: list[str], timeout: int
    ) -> subprocess.CompletedProcess[str]:
        result = self._process.run(
            [
                sys.executable,
                "-m",
                "flake8",
                *options,
                "--format",
                self.parser.OUTPUT_FORMAT,
                "--stdin-display-name",
                str(document.path),
                "-",
            ],
            payload=document.source,
            root=document.working_directory,
            timeout=timeout,
        )
        error = result.stderr.strip()
        if result.returncode not in (0, 1):
            raise RuntimeError(
                error or f"Flake8 failed with exit code {result.returncode}"
            )
        if error:
            raise RuntimeError(f"Flake8 returned unexpected stderr: {error}")
        return result
