from collections.abc import Callable, Iterable
from pathlib import Path

from ..config.schema import QualityConfig
from ..projects.files import ProjectFiles
from .base import AnalyzerAdapter
from .schema import SourceDocument, ToolFinding


class AnalyzerOrchestrator:
    def __init__(
        self,
        settings: QualityConfig,
        adapters: Iterable[AnalyzerAdapter],
        *,
        project: bool = False,
        verify: Callable[[], object] | None = None,
    ) -> None:
        registered = {adapter.name: adapter for adapter in adapters}
        self.input_suffixes = frozenset(
            suffix for adapter in registered.values() for suffix in adapter.suffixes
        )
        self._analyzers = tuple(
            (registered[tool.name], tool)
            for tool in settings.enabled_tools
            if project or not registered[tool.name].project_only
        )
        self._project = project
        self._verify = verify
        self._selection = ProjectFiles(settings.project) if settings.project else None
        if project:
            self._analyzers = tuple(
                sorted(self._analyzers, key=lambda item: item[0].project_priority)
            )

    def applicable(self, path: Path) -> bool:
        path = path.resolve()
        if self._selection is not None and self._selection.excluded(path):
            return False
        return any(path.suffix in adapter.suffixes for adapter, _ in self._analyzers)

    def analyze_documents(
        self, documents: tuple[SourceDocument, ...], *, baseline: bool = False
    ) -> list[ToolFinding]:
        if not documents and not self._project:
            return []
        if self._verify is not None:
            self._verify()
        findings = [
            finding
            for adapter, config in self._analyzers
            for finding in adapter.analyze(
                tuple(
                    document
                    for document in documents
                    if document.path.suffix in adapter.suffixes
                ),
                config,
                baseline=baseline,
            )
        ]
        if self._verify is not None:
            self._verify()
        return findings

    def analyze_files(self, paths: Iterable[Path]) -> list[ToolFinding]:
        cwd = Path.cwd()
        documents = tuple(
            SourceDocument(path.resolve(), path.read_text(encoding="utf-8"), cwd)
            for path in paths
            if self.applicable(path) and path.is_file()
        )
        return self.analyze_documents(documents)
