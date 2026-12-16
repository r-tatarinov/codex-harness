import fnmatch
import hashlib
import json
import os
from collections.abc import Iterator
from pathlib import Path

from codex_harness.checks.projects.parsing import ProjectConfiguration

from .global_policy import GlobalPolicy
from .schema import SCRIPT_SUFFIXES, ProjectSettings

NUXT_CONFIG_SUFFIXES = SCRIPT_SUFFIXES["javascript"] | SCRIPT_SUFFIXES["typescript"]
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
        ".pytest_cache",
        ".tox",
        ".nox",
        ".playwright-mcp",
        "playwright-report",
        "test-results",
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
PROTECTED_INPUT_FILES = POLICY_FILES | {"tox.ini", "pylintrc.toml", ".pylintrc.toml"}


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


class ProjectFiles:
    def __init__(
        self, settings: ProjectSettings, suffixes: frozenset[str] | None = None
    ) -> None:
        self._settings = settings
        self._suffixes = suffixes
        self._disabled = {
            suffix
            for name, extensions in SCRIPT_SUFFIXES.items()
            if name not in settings.languages
            for suffix in extensions
        }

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
        return (paths, hashlib.sha256(json.dumps(values).encode()).hexdigest())

    def policy_inputs(
        self, proposed: dict[Path, bytes] | None = None
    ) -> dict[str, str]:
        pending = proposed or {}
        paths = {}
        for path in (*self._paths(), *pending):
            if (
                path.name in PROTECTED_INPUT_FILES
                or path.name.startswith(POLICY_PREFIXES)
            ) and path.is_symlink():
                raise ValueError(f"Symlinked project input is not supported: {path}")
            if path.name in POLICY_FILES or path.name.startswith(POLICY_PREFIXES):
                paths[str(path.relative_to(self._settings.path))] = path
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
        return tuple(
            path
            for path in self._paths()
            if (self._suffixes is None or path.suffix in self._suffixes)
            and (not path.is_symlink())
        )

    def context_inputs(self) -> Iterator[Path]:
        return self._paths(dependencies=True)

    def formatting_inputs(self) -> dict[str, str]:
        path = self._settings.path / ".gitignore"
        if path.is_symlink():
            raise ValueError(f"Symlinked project input is not supported: {path}")
        if not path.exists():
            return {}
        return {".gitignore": hashlib.sha256(path.read_bytes()).hexdigest()}

    def _paths(self, *, dependencies: bool = False) -> Iterator[Path]:
        excluded = (
            EXCLUDED_DIRECTORIES - {"build", "dist", ".output", ".nuxt"}
            if dependencies
            else EXCLUDED_DIRECTORIES
        )
        for parent, directories, names in os.walk(
            self._settings.path,
            followlinks=False,
            onerror=self._dependency_error if dependencies else None,
        ):
            directory = Path(parent)
            if dependencies:
                yield directory
            if dependencies and any(
                name not in excluded and (directory / name).is_symlink()
                for name in directories
            ):
                raise ValueError("Linked project dependency directory")
            directories[:] = sorted(
                name
                for name in directories
                if name not in excluded and (not (directory / name).is_symlink())
            )
            for name in sorted(names):
                yield (directory / name)

    def _dependency_error(self, error: OSError) -> None:
        raise error

    def language_enabled(self, path: Path) -> bool:
        if path.name.startswith("nuxt.config.") and path.suffix in NUXT_CONFIG_SUFFIXES:
            return "nuxt" in self._settings.languages
        return path.suffix not in self._disabled

    def excluded(self, path: Path) -> bool:
        if not self.language_enabled(path) or not path.is_relative_to(
            self._settings.path
        ):
            return True
        relative = path.relative_to(self._settings.path)
        return bool(set(relative.parts) & EXCLUDED_DIRECTORIES) or any(
            fnmatch.fnmatch(relative.as_posix(), pattern)
            for pattern in self._settings.exclude
        )
