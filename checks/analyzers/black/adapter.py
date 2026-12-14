from ...config.schema import ToolConfig
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .runner import run_check, run_project_check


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
        if project and documents:
            reports = [run_project_check(documents, config)]
        else:
            reports = [run_check(document, config) for document in documents]
        return [
            self._finding(path, location)
            for report in reports
            for path, location in report.items()
        ]

    def _finding(self, path: str, location: list[int] | None) -> ToolFinding:
        if location is None:
            return ToolFinding(
                self.name, "BLACK_FORMAT", "File would be reformatted", path, 1
            )
        line, column = location
        return ToolFinding(
            self.name, "SyntaxError", "Source syntax is invalid", path, line, column
        )
