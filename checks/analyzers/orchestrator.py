import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path

from ..config.schema import QualityConfig
from ..projects.files import ProjectFiles
from .base import AnalyzerAdapter
from .errors import AnalyzerExecutionError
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
        enabled = [
            (registered[tool.name], tool)
            for tool in settings.enabled_tools
            if project or not registered[tool.name].project_only
        ]
        if project:
            enabled.sort(key=lambda item: item[0].project_priority)
        self.input_suffixes = frozenset(
            suffix for adapter, _ in enabled for suffix in adapter.project_suffixes
        )
        self._analyzers = tuple(enabled)
        self._project = project
        self._verify = verify
        self._selection = ProjectFiles(settings.project) if settings.project else None

    def analyze_files(
        self,
        paths: Iterable[Path],
        *,
        cwd: Path | None = None,
        progress: Callable[[str], None] | None = None,
        on_unavailable: Callable[[str], None] | None = None,
    ) -> list[ToolFinding]:
        directory = cwd or Path.cwd()
        documents = tuple(
            SourceDocument(path, path.read_text(encoding="utf-8"), directory)
            for path in map(Path.resolve, paths)
            if self.applicable(path) and path.is_file()
        )
        return self.analyze_documents(
            documents, progress=progress, on_unavailable=on_unavailable
        )

    def applicable(self, path: Path) -> bool:
        if self._selection is not None and self._selection.excluded(path):
            return False
        return any(path.suffix in adapter.suffixes for adapter, _ in self._analyzers)

    def analyze_documents(
        self,
        documents: tuple[SourceDocument, ...],
        *,
        baseline: bool = False,
        progress: Callable[[str], None] | None = None,
        on_unavailable: Callable[[str], None] | None = None,
    ) -> list[ToolFinding]:
        if not documents and not self._project:
            return []
        if self._verify is not None:
            self._verify()
        findings: list[ToolFinding] = []
        failures: dict[str, Exception] = {}
        for adapter, config in self._analyzers:
            if progress is not None:
                progress(config.name)
            selected = tuple(
                document
                for document in documents
                if document.path.suffix in adapter.suffixes
            )
            try:
                results = adapter.analyze(
                    selected, config, baseline=baseline, project=self._project
                )
                findings.extend(results)
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                RuntimeError,
                ImportError,
                SyntaxError,
                subprocess.SubprocessError,
            ) as exc:
                failures[config.name] = exc
        if self._verify is not None:
            self._verify()
        if failures:
            error = AnalyzerExecutionError(failures)
            if on_unavailable is None:
                raise error
            on_unavailable(str(error))
        if self._project and self._selection:
            return [
                item
                for item in findings
                if self._selection.language_enabled(Path(item.path))
            ]
        return findings
