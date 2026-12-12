import threading
from collections.abc import Callable
from pathlib import Path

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
        self, root: Path, directory: Path, connect: Callable[[Path], ProjectContext]
    ) -> None:
        self._connect = connect
        self._recent = AtomicFile(directory / "recent.json")
        self._guard = FileLock(directory / "recent.lock")
        self.changes = threading.Lock()
        self.activate(connect(root))

    def open_recent(self, project_id: str) -> ProjectContext:
        entry = next((p for p in self.projects() if p.id == project_id), None)
        if entry is None:
            raise ValueError("Open a new project with codex-harness ui --cwd PATH")
        root = Path(entry.root)
        if ProjectLocator(HARNESS_ROOT).find(root) not in (root, None):
            raise ValueError("Project root changed. Reopen with --cwd.")
        return self._connect(root)

    def activate(self, project: ProjectContext) -> None:
        if not project.selected:
            self.current = project
            return
        root = str(project.root)
        with self._guard.held():
            recent = [item for item in self._recent_paths() if item != root]
            self._recent.write_json([root, *recent[:19]])
        self.current = project

    def projects(self) -> list[ProjectRef]:
        roots = self._recent_paths()
        policy = GlobalPolicy(HARNESS_ROOT)
        if policy.enabled:
            roots.extend(
                name
                for name, entry in policy.projects().items()
                if isinstance(entry, dict) and entry.get("trust_level") == "trusted"
            )
        return [
            reference(path)
            for path in dict.fromkeys(map(Path, roots))
            if path.is_absolute()
            and policy.project_directory(path)
            and path.is_dir()
            and path.resolve() == path
        ]

    def _recent_paths(self) -> list[str]:
        roots = self._recent.read_json() if self._recent.path.exists() else []
        if not isinstance(roots, list) or not all(isinstance(s, str) for s in roots):
            raise ValueError("Invalid local project list")
        return roots
