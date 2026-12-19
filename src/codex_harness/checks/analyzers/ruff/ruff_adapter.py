import ast
from pathlib import Path

from codex_harness.checks.analyzers.analyzer_deadline import AnalyzerDeadline
from codex_harness.checks.analyzers.python_analyzer import PythonAnalyzer
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.symbol_index import SymbolIndex

from .ruff_findings import RuffFindings
from .ruff_options import METRIC_CODES, RuffOptions
from .ruff_process import RuffProcess


class RuffAdapter(PythonAnalyzer):
    ANALYZER_DEADLINE = AnalyzerDeadline
    RUFF_FINDINGS = RuffFindings
    SYMBOL_INDEX = SymbolIndex

    name = "ruff"
    PROCESS = RuffProcess
    OPTIONS = RuffOptions

    def __init__(self) -> None:
        self.normalizer = self.RUFF_FINDINGS()

    def available(self, root: Path) -> bool:
        return bool(self.PROCESS.executable())

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if not documents:
            return []
        process = self.PROCESS()
        options = self.OPTIONS(config)
        if project:
            return self._project(documents, process, options)
        findings: list[ToolFinding] = []
        for document in documents:
            findings.extend(self._regular(document, process, options))
            findings.extend(self._metrics(document, process, options))
        return findings

    def _project(
        self,
        documents: tuple[SourceDocument, ...],
        process: RuffProcess,
        options: RuffOptions,
    ) -> list[ToolFinding]:
        deadline = self.ANALYZER_DEADLINE(options.config)
        findings: list[ToolFinding] = []
        for group in process.project_batches(documents):
            regular = process.run_project_check(
                group, options.build_regular_options(), deadline.remaining()
            )
            findings.extend(
                item.ordinary() for item in regular if item.code not in METRIC_CODES
            )
            metrics = process.run_project_check(
                group, options.build_metric_options(), deadline.remaining()
            )
            sources = {str(document.path): document for document in group}
            indexes: dict[str, SymbolIndex | None] = {}
            for item in metrics:
                if item.code not in METRIC_CODES:
                    continue
                if item.path not in indexes:
                    try:
                        indexes[item.path] = self.SYMBOL_INDEX(
                            ast.parse(sources[item.path].source)
                        )
                    except SyntaxError:
                        indexes[item.path] = None
                symbols = indexes[item.path]
                if symbols is not None:
                    findings.append(item.metric(options.config.limits, symbols))
        return self.normalizer.collapse_nesting(findings)

    def _regular(
        self, document: SourceDocument, process: RuffProcess, options: RuffOptions
    ) -> list[ToolFinding]:
        diagnostics = process.run_check(
            document,
            options.build_regular_options(),
            options.config.timeout_seconds,
        )
        return [
            item.ordinary() for item in diagnostics if item.code not in METRIC_CODES
        ]

    def _metrics(
        self, document: SourceDocument, process: RuffProcess, options: RuffOptions
    ) -> list[ToolFinding]:
        try:
            tree = ast.parse(document.source, filename=str(document.path))
        except SyntaxError:
            return []
        diagnostics = process.run_check(
            document, options.build_metric_options(), options.config.timeout_seconds
        )
        if not diagnostics:
            return []
        symbols = self.SYMBOL_INDEX(tree)
        return self.normalizer.collapse_nesting(
            item.metric(options.config.limits, symbols) for item in diagnostics
        )
