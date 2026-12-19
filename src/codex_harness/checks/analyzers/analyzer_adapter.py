from pathlib import Path
from typing import Protocol

from codex_harness.checks.config.tool_config import ToolConfig

from .source_document import SourceDocument
from .tool_finding import ToolFinding


class AnalyzerAdapter(Protocol):
    name: str
    suffixes: frozenset[str]
    project_suffixes: frozenset[str]
    project_only: bool
    project_priority: int

    def available(self, root: Path) -> bool: ...

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        baseline: bool,
        project: bool = False,
    ) -> list[ToolFinding]: ...
