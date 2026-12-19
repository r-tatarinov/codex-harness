from pathlib import Path

from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.projects.project_settings import FRONTEND_INPUT_SUFFIXES

from .frontend_environment import FrontendEnvironment
from .frontend_parser import FrontendParser
from .node_process import NodeProcess


class FrontendAnalyzer:
    FRONTEND_PARSER = FrontendParser
    NODE_PROCESS = NodeProcess

    name: str
    ENVIRONMENT = FrontendEnvironment
    suffixes: frozenset[str]
    project_suffixes = FRONTEND_INPUT_SUFFIXES
    project_only = False
    project_priority = 20

    def __init__(self, process: NodeProcess | None = None) -> None:
        self._process = process or self.NODE_PROCESS()
        self.parser = self.FRONTEND_PARSER()

    def available(self, root: Path) -> bool:
        package = {"tsc": "typescript"}.get(self.name, self.name)
        environment = self.ENVIRONMENT(root)
        directory = environment.resolve({package})
        return (
            environment.executable("node") is not None
            and (directory / "node_modules" / package / "package.json").is_file()
        )

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]:
        if not documents and not self.project_only:
            return []
        return self.parser.findings(self._process.execute(self.name, documents, config))
