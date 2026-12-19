from codex_harness.checks.analyzers.python_analyzer import PythonAnalyzer
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig

from .mypy_parser import MypyParser
from .mypy_process import MypyProcess


class MypyAdapter(PythonAnalyzer):
    MYPY_PARSER = MypyParser

    name = "mypy"
    project_suffixes = PythonAnalyzer.project_suffixes | frozenset({".pyi"})
    PROCESS = MypyProcess

    def __init__(self) -> None:
        self.parser = self.MYPY_PARSER()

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
