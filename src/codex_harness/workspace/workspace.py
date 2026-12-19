import os
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.file_lock import FileLock
from codex_harness.checks.projects.global_policy import GlobalPolicy
from codex_harness.checks.projects.project_locator import ProjectLocator

from .folder_picker import FolderPicker
from .project_context import ProjectContext
from .project_ref import ProjectRef
from .workspace_busy_error import WorkspaceBusyError


class Workspace:
    ATOMIC_FILE = AtomicFile
    FOLDER_PICKER = FolderPicker
    GLOBAL_POLICY = GlobalPolicy
    PROJECT_LOCATOR = ProjectLocator

    def __init__(
        self,
        root: Path | None,
        directory: Path,
        connect: Callable[[Path], ProjectContext],
        *,
        global_scope: bool = False,
        port: int = 8765,
    ) -> None:
        self._connect = connect
        self._recent = self.ATOMIC_FILE(directory / "recent.json")
        self._selection = self.ATOMIC_FILE(directory / f"workspace-{port}.json")
        self._guard = FileLock(directory / "recent.lock")
        self.changes = threading.Lock()
        self.picker = self.FOLDER_PICKER()
        self._policy = self.GLOBAL_POLICY(HARNESS_ROOT)
        self._locator = self.PROJECT_LOCATOR(HARNESS_ROOT)
        initial = Path.home() if global_scope else self._initial_root(root)
        self.activate(connect(initial))

    def open_workspace(self, project_id: str) -> ProjectContext:
        if project_id == "global":
            return self._connect(Path.home())
        entry = next((p for p in self.projects() if p.id == project_id), None)
        if entry is None:
            raise ValueError("Reconnect this directory from the workspace menu")
        root = Path(entry.root)
        self._check_root(root)
        return self._connect(root)

    def open_local(self, root: Path) -> None:
        root = root.resolve()
        if not root.is_dir():
            raise ValueError("Project directory does not exist")
        self.activate(self._connect(self._initial_root(root)))

    def _initial_root(self, root: Path | None) -> Path:
        if root is None:
            root = self._last_root()
        cwd = root.resolve() if root else Path.cwd()
        if not self._policy.project_directory(cwd):
            return Path.home()
        located = self._locator.find(cwd)
        if root or (located and located != cwd):
            return located or cwd
        if any(
            (cwd / marker).exists()
            for marker in (
                ".codex/harness.toml",
                ".git",
                "pyproject.toml",
                "package.json",
                "tsconfig.json",
            )
        ):
            return cwd
        if str(cwd) in self._recent_paths():
            return cwd
        return self._policy.trusted_root(cwd) or Path.home()

    def _last_root(self) -> Path | None:
        if not self._selection.path.exists():
            return None
        selected = self._selection.read_json()
        if not isinstance(selected, str):
            raise TypeError("Invalid workspace selection")
        if selected == "global":
            return Path.home()
        project = next(
            (entry for entry in self.projects() if entry.id == selected), None
        )
        return Path(project.root) if project is not None else None

    def add_project(self, path: str) -> ProjectRef:
        root = Path(path)
        if root.parts[:1] == ("~",):
            root = Path.home().joinpath(*root.parts[1:])
        if not root.is_absolute() or ".." in root.parts or root.drive.startswith("\\"):
            raise ValueError("Enter an absolute local project path")
        self._check_directory(root)
        self._check_root(root)
        self._remember(root)
        return ProjectRef.from_root(root)

    def _check_directory(self, root: Path) -> None:
        if (
            not self._policy.project_directory(root)
            or root in Path.home().parents
            or root.is_relative_to(self._policy.home)
            or root in self._policy.home.parents
        ):
            raise ValueError("Select a project directory")
        if not root.is_dir() or root.resolve(strict=True) != root:
            raise ValueError("Use an existing directory without symbolic links")
        if not os.access(root, os.R_OK | os.X_OK):
            raise ValueError("Project directory is not accessible")
        if hasattr(os, "getuid") and root.stat().st_uid != os.getuid():
            raise ValueError("Select a directory owned by the current user")

    def _check_root(self, root: Path) -> None:
        if self._locator.find(root) not in (root, None):
            raise ValueError("Select the project root")

    @contextmanager
    def idle(self) -> Iterator[None]:
        if not self.changes.acquire(blocking=False):
            raise WorkspaceBusyError("Another operation is in progress")
        try:
            if self.current.operation.status == "running":
                raise WorkspaceBusyError("An installation is in progress")
            yield
        finally:
            self.changes.release()

    def activate(self, project: ProjectContext) -> None:
        self._selection.write_json(project.ref.id)
        if not project.global_scope:
            self._remember(project.root)
        self.current = project

    def _remember(self, path: Path) -> None:
        root = str(path)
        with self._guard.held():
            recent = [item for item in self._recent_paths() if item != root]
            self._recent.write_json([root, *recent[:19]])

    def projects(self) -> list[ProjectRef]:
        roots = self._recent_paths()
        roots.extend(
            name
            for name, entry in self._policy.projects().items()
            if isinstance(entry, dict) and entry.get("trust_level") == "trusted"
        )
        return [
            ProjectRef.from_root(path)
            for path in dict.fromkeys(map(Path, roots))
            if path.is_absolute()
            and self._policy.project_directory(path)
            and path.is_dir()
            and path.resolve() == path
        ]

    def _recent_paths(self) -> list[str]:
        roots = self._recent.read_json() if self._recent.path.exists() else []
        if not isinstance(roots, list) or not all(isinstance(s, str) for s in roots):
            raise ValueError("Invalid local project list")
        return roots
