import ast
from pathlib import Path

from codex_harness.checks.analyzers.analyzer_deadline import AnalyzerDeadline
from codex_harness.checks.analyzers.python_analyzer import PythonAnalyzer
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.symbol_index import SymbolIndex

from .flake8_process import Flake8Process


class Flake8Adapter(PythonAnalyzer):
    ANALYZER_DEADLINE = AnalyzerDeadline
    SYMBOL_INDEX = SymbolIndex

    name = "flake8"
    PROCESS = Flake8Process

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        process = self.PROCESS(config)
        if project:
            return self._project(documents, process, baseline)
        findings: list[ToolFinding] = []
        for document in documents:
            try:
                tree = ast.parse(document.source, filename=str(document.path))
            except SyntaxError as exc:
                findings.extend(self._syntax_error(document, exc, baseline))
                continue
            findings.extend(process.run_regular_check(document))
            findings.extend(self._metrics(document, process, tree))
        return findings

    def _project(
        self,
        documents: tuple[SourceDocument, ...],
        process: Flake8Process,
        baseline: bool,
    ) -> list[ToolFinding]:
        config = process.config
        deadline = self.ANALYZER_DEADLINE(config)
        findings: list[ToolFinding] = []
        valid = []
        for document in documents:
            try:
                ast.parse(document.source, filename=str(document.path))
            except SyntaxError as exc:
                findings.extend(self._syntax_error(document, exc, baseline))
            else:
                valid.append(document)
        if not valid:
            return findings
        selected = tuple(valid)
        ordinary = process.run_project_check(
            selected, deadline.remaining(), metric=False
        )
        for name, output in ordinary.items():
            findings.extend(process.parser.parse_regular_output(output, 1, Path(name)))
        if "CFQ001" not in config.rules.get("select", ()):
            return findings
        metrics = process.run_project_check(selected, deadline.remaining(), metric=True)
        sources = {str(document.path): document.source for document in selected}
        for name, output in metrics.items():
            symbols = self.SYMBOL_INDEX(ast.parse(sources[name]))
            findings.extend(
                item.metric(config.limits["CFQ001"], symbols)
                for item in process.parser.parse_metric_output(output, 1, Path(name))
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
        self, document: SourceDocument, process: Flake8Process, tree: ast.AST
    ) -> list[ToolFinding]:
        config = process.config
        if "CFQ001" not in config.rules.get("select", ()):
            return []
        diagnostics = process.run_metric_check(document)
        if not diagnostics:
            return []
        symbols = self.SYMBOL_INDEX(tree)
        return [item.metric(config.limits["CFQ001"], symbols) for item in diagnostics]
