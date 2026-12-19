from pathlib import Path

from .global_policy import GlobalPolicy
from .project_configuration import ProjectConfiguration


class ProjectLocator:
    PROJECT = ProjectConfiguration
    GLOBAL_POLICY = GlobalPolicy

    def __init__(self, state_root: Path | None = None) -> None:
        self._state_root = state_root

    def find(self, cwd: Path) -> Path | None:
        cwd = cwd.resolve()
        trusted = None
        fallback = None
        if self._state_root is not None:
            defaults = self.GLOBAL_POLICY(self._state_root)
            if defaults.enabled:
                trusted = defaults.trusted_root(cwd)
                fallback = cwd
        for root in (cwd, *cwd.parents):
            if root == trusted:
                return root
            if (root / ".codex/harness.toml").is_file():
                return root
            if self._state_root is None:
                continue
            project = self.PROJECT(root)
            if project.approval_path(self._state_root).is_file():
                return root
        return fallback
