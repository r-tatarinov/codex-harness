import ast

from ...config.schema import ToolConfig
from ...symbol_index import SymbolIndex
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .normalization import to_finding
from .runner import run_metric_check, run_regular_check


class Flake8Adapter(PythonAnalyzer):
    name = "flake8"

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
    ) -> list[ToolFinding]:
        findings: list[ToolFinding] = []
        for document in documents:
            try:
                tree = ast.parse(document.source, filename=str(document.path))
            except SyntaxError as exc:
                findings.extend(self._syntax_error(document, exc, baseline))
                continue
            findings.extend(run_regular_check(document, config))
            findings.extend(self._metrics(document, config, tree))
        return findings

    def _syntax_error(
        self, document: SourceDocument, error: SyntaxError, baseline: bool
    ) -> list[ToolFinding]:
        if baseline:
            return []
        return [
            ToolFinding(
                self.name,
                "SyntaxError",
                error.msg,
                str(document.path),
                error.lineno or 1,
                error.offset or 1,
            )
        ]

    def _metrics(
        self, document: SourceDocument, config: ToolConfig, tree: ast.AST
    ) -> list[ToolFinding]:
        if "CFQ001" not in config.rules.get("select", ()):
            return []
        diagnostics = run_metric_check(document, config)
        if not diagnostics:
            return []
        symbols = SymbolIndex(tree)
        return [
            to_finding(item, config.limits["CFQ001"], symbols) for item in diagnostics
        ]
