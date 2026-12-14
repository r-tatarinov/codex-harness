import fnmatch
import hashlib
import json
import os
from pathlib import Path

from .global_policy import GlobalPolicy
from .parsing import approval_path
from .schema import ProjectSettings

EXCLUDED_DIRECTORIES = frozenset(
    {
        ".git",
        "node_modules",
        ".nuxt",
        ".output",
        "dist",
        "build",
        ".venv",
        "venv",
        "__pycache__",
        ".mypy_cache",
        ".ruff_cache",
    }
)


POLICY_FILES = frozenset(
    {
        "harness.toml",
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "hooks.json",
        "config.toml",
        ".prettierignore",
        ".editorconfig",
        ".eslintignore",
        "pyproject.toml",
        "setup.cfg",
        ".flake8",
        ".pylintrc",
        "pylintrc",
        "mypy.ini",
        ".mypy.ini",
        "ruff.toml",
        ".ruff.toml",
        ".npmrc",
        ".yarnrc.yml",
    }
)
POLICY_PREFIXES = (
    "tsconfig",
    "eslint.config",
    ".eslintrc",
    ".prettierrc",
    "prettier.config",
    "nuxt.config",
)


class ProjectLocator:
    def __init__(self, state_root: Path | None = None) -> None:
        self._state_root = state_root

    def find(self, cwd: Path) -> Path | None:
        cwd = cwd.resolve()
        trusted = None
        fallback = None
        if self._state_root is not None:
            defaults = GlobalPolicy(self._state_root)
            if defaults.enabled:
                trusted = defaults.trusted_root(cwd)
                fallback = cwd
        for root in (cwd, *cwd.parents):
            if root == trusted:
                return root
            registered = (
                self._state_root is not None
                and approval_path(root, self._state_root).is_file()
            )
            if (root / ".codex/harness.toml").is_file() or registered:
                return root
        return fallback


class ProjectFiles:
    def __init__(
        self, settings: ProjectSettings, suffixes: frozenset[str] | None = None
    ) -> None:
        self._settings = settings
        self._suffixes = suffixes

    def verify_unchanged(self, expected: str, stage: str) -> None:
        _, current = self.snapshot()
        if current != expected:
            raise ValueError(f"Project changed during {stage}")

    def snapshot(self) -> tuple[tuple[Path, ...], str]:
        paths = self.inputs()
        values = [
            (
                str(path.relative_to(self._settings.path)),
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
            for path in paths
        ]
        return paths, hashlib.sha256(json.dumps(values).encode()).hexdigest()

    def policy_inputs(
        self, proposed: dict[Path, bytes] | None = None
    ) -> dict[str, str]:
        pending = proposed or {}
        paths = {
            str(path.relative_to(self._settings.path)): path
            for path in (*self.inputs(), *pending)
            if path.name in POLICY_FILES or path.name.startswith(POLICY_PREFIXES)
        }
        for name in self._settings.policy_files:
            path = (self._settings.path / name).resolve()
            if not path.is_relative_to(self._settings.path):
                raise ValueError(f"Policy input escapes project root: {name}")
            paths[name] = path
        return {
            name: hashlib.sha256(
                pending[path] if path in pending else path.read_bytes()
            ).hexdigest()
            for name, path in paths.items()
        }

    def inputs(self) -> tuple[Path, ...]:
        files = []
        for parent, directories, names in os.walk(
            self._settings.path, followlinks=False
        ):
            directory = Path(parent)
            directories[:] = sorted(set(directories) - EXCLUDED_DIRECTORIES)
            if any((directory / name).is_symlink() for name in directories):
                raise ValueError(f"Symlinked source directory is unsupported: {parent}")
            for name in sorted(names):
                path = directory / name
                if self._suffixes is not None and path.suffix not in self._suffixes:
                    continue
                if path.is_symlink():
                    raise ValueError(
                        f"Symlinked project input is not supported: {path}"
                    )
                files.append(path)
        return tuple(files)

    def excluded(self, path: Path) -> bool:
        relative = path.relative_to(self._settings.path)
        return bool(set(relative.parts) & EXCLUDED_DIRECTORIES) or any(
            fnmatch.fnmatch(relative.as_posix(), pattern)
            for pattern in self._settings.exclude
        )
