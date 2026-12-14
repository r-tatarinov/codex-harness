from ...config.schema import ToolConfig
from ..deadline import AnalyzerDeadline
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .parsing import parse_output
from .runner import run_check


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
        deadline = AnalyzerDeadline(config) if project else None
        findings: list[ToolFinding] = []
        for document in documents:
            current = deadline.configuration() if deadline else config
            findings.extend(
                parse_output(run_check(document, current), str(document.path))
            )
        return findings
