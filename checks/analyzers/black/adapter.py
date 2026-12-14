from ...config.schema import ToolConfig
from ..python import PythonAnalyzer
from ..schema import SourceDocument, ToolFinding
from .parsing import to_finding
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
            to_finding(path, location)
            for report in reports
            for path, location in report.items()
        ]
