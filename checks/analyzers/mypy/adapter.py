from ...config.schema import ToolConfig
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
    ) -> list[ToolFinding]:
        findings: list[ToolFinding] = []
        for document in documents:
            findings.extend(
                parse_output(run_check(document, config), str(document.path))
            )
        return findings
