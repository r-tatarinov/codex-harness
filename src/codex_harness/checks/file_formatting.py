import stat
from collections.abc import Callable
from pathlib import Path

from codex_harness.checks.analyzers.formatter_adapter import FormatterAdapter
from codex_harness.checks.analyzers.registry import FORMATTERS
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.config.paths import CONFIG_PATH, HARNESS_ROOT
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.projects.project_files import ProjectFiles
from codex_harness.checks.projects.project_settings import ProjectSettings

from .atomic_file import AtomicFile
from .file_lock import FileLock
from .formatting_edit import FormattingEdit
from .formatting_plan import FormattingPlan


class FileFormatting:
    FORMATTERS = FORMATTERS
    LOADER = ConfigurationLoader
    FILE = AtomicFile
    SELECTION = ProjectFiles

    def __init__(
        self,
        cwd: Path,
        loader: ConfigurationLoader | None = None,
        state_root: Path = HARNESS_ROOT,
    ) -> None:
        self.cwd = cwd.resolve()
        self.loader = loader or self.LOADER(CONFIG_PATH)
        self.state_root = state_root.resolve()

    def preview(self, requested: list[Path]) -> FormattingPlan:
        settings = self.loader.load_for(self.cwd, self.state_root, read_only=True)
        root = settings.project.path if settings.project else self.cwd
        paths, skipped = self._selected_paths(requested, root, settings)
        originals = {path: path.read_bytes() for path in paths}
        modes = {path: stat.S_IMODE(path.stat().st_mode) for path in paths}
        grouped: dict[str, list[SourceDocument]] = {}
        formatters = self._formatters(settings)
        for path, source in originals.items():
            formatter = next(
                (item for item in formatters if path.suffix in item.suffixes), None
            )
            if formatter is None:
                raise ValueError(f"No enabled formatter supports {path}")
            grouped.setdefault(formatter.name, []).append(
                SourceDocument(path, source.decode("utf-8"), root)
            )
        execution = settings.for_project() if len(paths) > 1 else settings
        result: dict[str, str] = {}
        for formatter in formatters:
            documents = grouped.get(formatter.name)
            if documents:
                result.update(
                    formatter.format_documents(
                        tuple(documents), execution.tools[formatter.name]
                    )
                )
        edits = []
        for path, source in originals.items():
            formatted = result.get(str(path))
            if formatted is None:
                skipped.append(path)
            else:
                edits.append(
                    FormattingEdit(path, source, formatted.encode("utf-8"), modes[path])
                )
        return FormattingPlan(root, settings, tuple(edits), tuple(skipped))

    def apply(
        self,
        plan: FormattingPlan,
        on_written: Callable[[Path], None] | None = None,
    ) -> None:
        self.state_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with FileLock(self.state_root / "format.lock").held():
            current = self.loader.load_for(self.cwd, self.state_root, read_only=True)
            root = current.project.path if current.project else self.cwd
            if current != plan.settings or root != plan.root:
                raise ValueError(
                    "Configuration changed while formatting; preview again"
                )
            for edit in plan.edits:
                self._verify(edit, root)
            for edit in plan.edits:
                if edit.changed:
                    self._verify(edit, root)
                    file = self.FILE(edit.path)
                    file.write_bytes(edit.formatted, mode=edit.mode)
                    if on_written is not None:
                        on_written(edit.path)

    def _selected_paths(
        self, requested: list[Path], root: Path, settings: QualityConfig
    ) -> tuple[tuple[Path, ...], list[Path]]:
        selection = self.SELECTION(settings.project or ProjectSettings(str(root)))
        selected = []
        skipped = []
        paths = dict.fromkeys(self._path(self.cwd / path, root) for path in requested)
        for path in paths:
            if selection.excluded(path):
                skipped.append(path)
            else:
                selected.append(path)
        return tuple(selected), skipped

    def _formatters(self, settings: QualityConfig) -> tuple[FormatterAdapter, ...]:
        registered = {factory.name: factory for factory in self.FORMATTERS}
        return tuple(
            registered[tool.name]()
            for tool in settings.enabled_tools
            if tool.name in registered
        )

    def _verify(self, edit: FormattingEdit, root: Path) -> None:
        path = self._path(edit.path, root)
        if (
            path != edit.path
            or path.read_bytes() != edit.original
            or stat.S_IMODE(path.stat().st_mode) != edit.mode
        ):
            raise ValueError(
                f"File changed while formatting; preview again: {edit.path}"
            )

    def _path(self, path: Path, root: Path) -> Path:
        if path.name.casefold() in {"agents.md", "agents.override.md"}:
            raise ValueError(f"Harness never rewrites instruction files: {path}")
        if path.is_symlink():
            raise ValueError(f"Refusing to format a symbolic link: {path}")
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or not resolved.is_file():
            raise ValueError(
                f"Formatting requires a regular file inside {root}: {path}"
            )
        return resolved
