import ast
from itertools import batched
from pathlib import Path

from ...config.schema import ToolConfig
from ...symbol_index import SymbolIndex
from ..deadline import AnalyzerDeadline
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .normalization import to_finding
from .parsing import parse_metric_output, parse_regular_output
from .runner import run_metric_check, run_project_check, run_regular_check


class Flake8Adapter(PythonAnalyzer):
    name = "flake8"

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if project:
            return self._project(documents, config, baseline)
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

    def _project(
        self, documents: tuple[SourceDocument, ...], config: ToolConfig, baseline: bool
    ) -> list[ToolFinding]:
        deadline = AnalyzerDeadline(config)
        findings: list[ToolFinding] = []
        for group in batched(documents, 32):
            trees = {}
            for document in group:
                try:
                    trees[str(document.path)] = ast.parse(document.source)
                except SyntaxError as exc:
                    findings.extend(self._syntax_error(document, exc, baseline))
            valid = tuple(document for document in group if str(document.path) in trees)
            if not valid:
                continue
            ordinary = run_project_check(
                valid, config, deadline.remaining(), metric=False
            )
            for name, output in ordinary.items():
                findings.extend(parse_regular_output(output, 1, Path(name)))
            if "CFQ001" not in config.rules.get("select", ()):
                continue
            metrics = run_project_check(
                valid, config, deadline.remaining(), metric=True
            )
            for name, output in metrics.items():
                symbols = SymbolIndex(trees[name])
                findings.extend(
                    to_finding(item, config.limits["CFQ001"], symbols)
                    for item in parse_metric_output(output, 1, Path(name))
                )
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
