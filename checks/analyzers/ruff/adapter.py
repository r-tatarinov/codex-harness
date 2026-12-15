import ast
from pathlib import Path

from ...config.schema import ToolConfig
from ...symbol_index import SymbolIndex
from ..deadline import AnalyzerDeadline
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .configuration import METRIC_CODES, RuffOptions
from .normalization import RuffFindings
from .runner import RuffProcess


class RuffAdapter(PythonAnalyzer):
    name = "ruff"
    PROCESS = RuffProcess
    OPTIONS = RuffOptions

    def __init__(self) -> None:
        self.normalizer = RuffFindings()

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
        deadline = AnalyzerDeadline(options.config)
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
                        indexes[item.path] = SymbolIndex(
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
        symbols = SymbolIndex(tree)
        return self.normalizer.collapse_nesting(
            item.metric(options.config.limits, symbols) for item in diagnostics
        )
