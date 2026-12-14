from ...config.schema import ToolConfig
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .parsing import file_findings, project_findings
from .runner import run_check, run_project_check


class MypyAdapter(PythonAnalyzer):
    name = "mypy"
    project_suffixes = PythonAnalyzer.project_suffixes | frozenset({".pyi"})

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if project and documents:
            return project_findings(run_project_check(documents, config), documents)
        findings: list[ToolFinding] = []
        for document in documents:
            messages = run_check(document, config)
            findings.extend(file_findings(messages, str(document.path)))
        return findings
