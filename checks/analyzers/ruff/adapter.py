import ast
from itertools import batched
from pathlib import Path

from ...config.schema import ToolConfig
from ...symbol_index import SymbolIndex
from ..deadline import AnalyzerDeadline
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .configuration import METRIC_CODES, build_metric_options, build_regular_options
from .normalization import collapse_nesting, ordinary_finding, to_finding
from .runner import command, run_check, run_project_check


class RuffAdapter(PythonAnalyzer):
    name = "ruff"

    def available(self, root: Path) -> bool:
        return bool(command())

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if project:
            return self._project(documents, config)
        findings: list[ToolFinding] = []
        for document in documents:
            findings.extend(self._regular(document, config))
            findings.extend(self._metrics(document, config))
        return findings

    def _project(
        self, documents: tuple[SourceDocument, ...], config: ToolConfig
    ) -> list[ToolFinding]:
        deadline = AnalyzerDeadline(config)
        findings: list[ToolFinding] = []
        for group in batched(documents, 32):
            regular = run_project_check(
                group, build_regular_options(config), deadline.remaining()
            )
            findings.extend(
                ordinary_finding(item)
                for item in regular
                if item.code not in METRIC_CODES
            )
            metrics = run_project_check(
                group, build_metric_options(config), deadline.remaining()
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
                    findings.append(to_finding(item, config.limits, symbols))
        return collapse_nesting(findings)

    def _regular(
        self, document: SourceDocument, config: ToolConfig
    ) -> list[ToolFinding]:
        diagnostics = run_check(
            document, build_regular_options(config), config.timeout_seconds
        )
        return [
            ordinary_finding(item)
            for item in diagnostics
            if item.code not in METRIC_CODES
        ]

    def _metrics(
        self, document: SourceDocument, config: ToolConfig
    ) -> list[ToolFinding]:
        try:
            tree = ast.parse(document.source, filename=str(document.path))
        except SyntaxError:
            return []
        diagnostics = run_check(
            document, build_metric_options(config), config.timeout_seconds
        )
        if not diagnostics:
            return []
        symbols = SymbolIndex(tree)
        return collapse_nesting(
            to_finding(item, config.limits, symbols) for item in diagnostics
        )
