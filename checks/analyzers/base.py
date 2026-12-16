from pathlib import Path
from typing import Protocol

from ..config.schema import ToolConfig
from .schema import SourceDocument, ToolFinding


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


class AnalyzerConfigurationPolicy(Protocol):
    def validate(self, config: ToolConfig) -> None: ...


class FormatterAdapter(Protocol):
    name: str
    suffixes: frozenset[str]

    def format_documents(
        self, documents: tuple[SourceDocument, ...], config: ToolConfig
    ) -> dict[str, str]: ...
