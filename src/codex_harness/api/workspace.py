import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from litestar.exceptions import HTTPException

from ..checks.config import HARNESS_ROOT
from ..checks.locking import FileLock
from ..checks.projects.files import ProjectLocator
from ..checks.projects.global_policy import GlobalPolicy
from ..checks.storage import AtomicFile
from .context import ProjectContext
from .project_schema import ProjectRef
from .project_values import reference


class Workspace:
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
        self._recent = AtomicFile(directory / "recent.json")
        self._selection = AtomicFile(directory / f"workspace-{port}.json")
        self._guard = FileLock(directory / "recent.lock")
        self.changes = threading.Lock()
        self._policy = GlobalPolicy(HARNESS_ROOT)
        self._locator = ProjectLocator(HARNESS_ROOT)
        initial = Path.home() if global_scope else self._initial_root(root)
        self.activate(connect(initial))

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

    def open_workspace(self, project_id: str) -> ProjectContext:
        if project_id == "global":
            return self._connect(Path.home())
        entry = next((p for p in self.projects() if p.id == project_id), None)
        if entry is None:
            raise ValueError("Open a new project with codex-harness ui --cwd PATH")
        root = Path(entry.root)
        if self._locator.find(root) not in (root, None):
            raise ValueError("Project root changed. Reopen with --cwd.")
        return self._connect(root)

    def open_local(self, root: Path) -> None:
        root = root.resolve()
        if not root.is_dir():
            raise ValueError("Project directory does not exist")
        self.activate(self._connect(self._initial_root(root)))

    @contextmanager
    def idle(self) -> Iterator[None]:
        if not self.changes.acquire(blocking=False):
            raise HTTPException(
                status_code=409, detail="Another operation is in progress"
            )
        try:
            if self.current.operation.status == "running":
                raise HTTPException(
                    status_code=409, detail="An installation is in progress"
                )
            yield
        finally:
            self.changes.release()

    def activate(self, project: ProjectContext) -> None:
        self._selection.write_json(project.ref.id)
        if project.global_scope:
            self.current = project
            return
        root = str(project.root)
        with self._guard.held():
            recent = [item for item in self._recent_paths() if item != root]
            self._recent.write_json([root, *recent[:19]])
        self.current = project

    def projects(self) -> list[ProjectRef]:
        roots = self._recent_paths()
        roots.extend(
            name
            for name, entry in self._policy.projects().items()
            if isinstance(entry, dict) and entry.get("trust_level") == "trusted"
        )
        return [
            reference(path)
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
