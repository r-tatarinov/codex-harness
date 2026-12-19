from codex_harness.checks.analyzers.python_analyzer import PythonAnalyzer
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig

from .pylint_parser import PylintParser
from .pylint_process import PylintProcess


class PylintAdapter(PythonAnalyzer):
    PYLINT_PARSER = PylintParser

    name = "pylint"
    PROCESS = PylintProcess

    def __init__(self) -> None:
        self.parser = self.PYLINT_PARSER()

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        process = self.PROCESS(config)
        if project and documents:
            return self._project_findings(
                process.run_project_check(documents), documents
            )
        findings: list[ToolFinding] = []
        for document in documents:
            output = process.run_check(document)
            findings.extend(self.parser.parse_output(output, str(document.path)))
        return findings

    def _project_findings(
        self, outputs: list[str], documents: tuple[SourceDocument, ...]
    ) -> list[ToolFinding]:
        order = {str(document.path): i for i, document in enumerate(documents)}
        findings = []
        paths = set(order)
        for output in outputs:
            findings.extend(self.parser.project_findings(output, paths))
        findings.sort(key=lambda finding: order[finding.path])
        return findings
