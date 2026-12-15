from ...config.schema import ToolConfig
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .parsing import MypyParser
from .runner import MypyProcess


class MypyAdapter(PythonAnalyzer):
    name = "mypy"
    project_suffixes = PythonAnalyzer.project_suffixes | frozenset({".pyi"})
    PROCESS = MypyProcess

    def __init__(self) -> None:
        self.parser = MypyParser()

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
            return self.parser.project_findings(
                process.run_project_check(documents), documents
            )
        findings: list[ToolFinding] = []
        for document in documents:
            messages = process.run_check(document)
            findings.extend(self.parser.file_findings(messages, str(document.path)))
        return findings
