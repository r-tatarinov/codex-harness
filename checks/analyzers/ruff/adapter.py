import ast
from pathlib import Path

from ...config.schema import ToolConfig
from ...symbol_index import SymbolIndex
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .configuration import METRIC_CODES, build_metric_options, build_regular_options
from .normalization import collapse_nesting, ordinary_finding, to_finding
from .runner import command, run_check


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
    ) -> list[ToolFinding]:
        findings: list[ToolFinding] = []
        for document in documents:
            findings.extend(self._regular(document, config))
            findings.extend(self._metrics(document, config))
        return findings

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
