from ...config.schema import ToolConfig
from ..deadline import AnalyzerDeadline
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .runner import run_check


class BlackAdapter(PythonAnalyzer):
    name = "black"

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
            if run_check(document, current):
                findings.append(
                    ToolFinding(
                        self.name,
                        "BLACK_FORMAT",
                        "File would be reformatted",
                        str(document.path),
                        1,
                    )
                )
        return findings
