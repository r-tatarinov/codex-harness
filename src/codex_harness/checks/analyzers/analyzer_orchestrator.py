import subprocess
from collections.abc import Callable, Iterable, Iterator
from functools import partial
from pathlib import Path

from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.projects.project_files import ProjectFiles

from .analyzer_adapter import AnalyzerAdapter
from .analyzer_deadline import AnalyzerDeadline
from .analyzer_execution_error import AnalyzerExecutionError
from .source_document import SourceDocument
from .tool_finding import ToolFinding


class AnalyzerOrchestrator:
    ANALYZER_DEADLINE = AnalyzerDeadline
    PROJECT_FILES = ProjectFiles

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
        self._selection = (
            self.PROJECT_FILES(settings.project) if settings.project else None
        )

    def analyze_files(
        self,
        paths: Iterable[Path],
        *,
        cwd: Path | None = None,
        progress: Callable[[str], None] | None = None,
        on_unavailable: Callable[[str], None] | None = None,
    ) -> list[ToolFinding]:
        directory = cwd or Path.cwd()
        selected = tuple(
            path
            for path in map(Path.resolve, paths)
            if self.applicable(path) and path.is_file()
        )
        return self._analyze(
            partial(self._read, selected, directory),
            baseline=False,
            progress=progress,
            on_unavailable=on_unavailable,
        )

    def _read(
        self, paths: tuple[Path, ...], directory: Path, suffixes: frozenset[str]
    ) -> Iterator[SourceDocument]:
        for path in paths:
            if path.suffix in suffixes:
                yield SourceDocument(path, path.read_bytes().decode("utf-8"), directory)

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
        return self._analyze(
            lambda suffixes: (
                document for document in documents if document.path.suffix in suffixes
            ),
            baseline=baseline,
            progress=progress,
            on_unavailable=on_unavailable,
        )

    def _analyze(
        self,
        sources: Callable[[frozenset[str]], Iterable[SourceDocument]],
        *,
        baseline: bool,
        progress: Callable[[str], None] | None,
        on_unavailable: Callable[[str], None] | None,
    ) -> list[ToolFinding]:
        self.verify()
        findings: list[ToolFinding] = []
        failures: dict[str, Exception] = {}
        for adapter, config in self._analyzers:
            if progress is not None:
                progress(config.name)
            try:
                deadline = self.ANALYZER_DEADLINE(config)
                for selected in self._groups(
                    sources(adapter.suffixes),
                    getattr(adapter, "project_batch_size", 0) if self._project else 0,
                ):
                    findings.extend(
                        adapter.analyze(
                            selected,
                            deadline.configuration(),
                            baseline=baseline,
                            project=self._project,
                        )
                    )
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
        self.verify()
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

    def verify(self) -> None:
        if self._verify is not None:
            self._verify()

    def _groups(
        self, documents: Iterable[SourceDocument], maximum: int
    ) -> Iterator[tuple[SourceDocument, ...]]:
        if not maximum:
            yield tuple(documents)
            return
        group: list[SourceDocument] = []
        size = 0
        for document in documents:
            source_size = len(document.source.encode("utf-8"))
            if group and (
                len(group) >= maximum or size + source_size > 2 * 1024 * 1024
            ):
                yield tuple(group)
                group = []
                size = 0
            group.append(document)
            size += source_size
        if group:
            yield tuple(group)
