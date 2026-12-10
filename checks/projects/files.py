import fnmatch
import hashlib
import json
import os
from pathlib import Path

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


class ProjectLocator:
    def __init__(self, state_root: Path | None = None) -> None:
        self._state_root = state_root

    def find(self, cwd: Path) -> Path | None:
        for root in (cwd.resolve(), *cwd.resolve().parents):
            key = hashlib.sha256(str(root).encode()).hexdigest()
            registered = (
                self._state_root is not None
                and (self._state_root / "projects" / f"{key}.json").is_file()
            )
            if (root / ".codex/harness.toml").is_file() or registered:
                return root
        return None


class ProjectFiles:
    def __init__(
        self, settings: ProjectSettings, suffixes: frozenset[str] | None = None
    ) -> None:
        self._settings = settings
        self._suffixes = suffixes

    def excluded(self, path: Path) -> bool:
        relative = path.relative_to(self._settings.path)
        return bool(set(relative.parts) & EXCLUDED_DIRECTORIES) or any(
            fnmatch.fnmatch(relative.as_posix(), pattern)
            for pattern in self._settings.exclude
        )

    def inputs(self) -> tuple[Path, ...]:
        files = []
        for parent, directories, names in os.walk(
            self._settings.path, followlinks=False
        ):
            if any(
                (Path(parent) / name).is_symlink()
                for name in directories
                if name not in EXCLUDED_DIRECTORIES
            ):
                raise ValueError(f"Symlinked source directory is unsupported: {parent}")
            directories[:] = sorted(
                name
                for name in directories
                if name not in EXCLUDED_DIRECTORIES
                and not (Path(parent) / name).is_symlink()
            )
            for name in sorted(names):
                path = Path(parent) / name
                if path.is_symlink():
                    raise ValueError(
                        f"Symlinked project input is not supported: {path}"
                    )
                files.append(path)
        return tuple(files)

    def sources(self) -> tuple[Path, ...]:
        return tuple(path for path in self.inputs() if not self.excluded(path))

    def fingerprint(self) -> str:
        values = [
            (
                str(path.relative_to(self._settings.path)),
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
            for path in self.inputs()
            if self._suffixes is None or path.suffix in self._suffixes
        ]
        return hashlib.sha256(json.dumps(values).encode()).hexdigest()

    def policy_inputs(self) -> dict[str, str]:
        names = {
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
        values = {}
        for path in self.inputs():
            relative = str(path.relative_to(self._settings.path))
            if path.name in names or path.name.startswith(
                (
                    "tsconfig",
                    "eslint.config",
                    ".eslintrc",
                    ".prettierrc",
                    "prettier.config",
                    "nuxt.config",
                )
            ):
                values[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
        for name in self._settings.policy_files:
            path = (self._settings.path / name).resolve()
            if not path.is_relative_to(self._settings.path):
                raise ValueError(f"Policy input escapes project root: {name}")
            values[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return values
