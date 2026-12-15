from ...config.schema import ToolConfig
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .runner import BlackProcess


class BlackAdapter(PythonAnalyzer):
    name = "black"
    PROCESS = BlackProcess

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
            reports = [process.run_project_check(documents)]
        else:
            reports = [process.run_check(document) for document in documents]
        return [
            self._finding(path, location)
            for report in reports
            for path, location in report.items()
        ]

    def _finding(self, path: str, location: list[int] | None) -> ToolFinding:
        if location is None:
            return ToolFinding(
                "black", "BLACK_FORMAT", "File would be reformatted", path, 1
            )
        line, column = location
        return ToolFinding(
            "black", "SyntaxError", "Source syntax is invalid", path, line, column
        )
