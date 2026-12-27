import hashlib
import importlib.util
import json
import os
import shutil
import site
import stat
import sys
import sysconfig
from collections.abc import Iterator
from dataclasses import asdict
from importlib.metadata import entry_points
from pathlib import Path
from typing import cast

from codex_harness import __version__
from codex_harness.checks.analyzers.process_slots import ProcessSlots
from codex_harness.checks.config.quality_config import QualityConfig

from .configuration_safety import ConfigurationSafety
from .project_files import ProjectFiles
from .project_settings import (
    FRONTEND_ANALYZERS,
    FRONTEND_INPUT_SUFFIXES,
    PYTHON_ANALYZERS,
    ProjectSettings,
)


class AnalysisContext:
    CONFIGURATION_SAFETY = ConfigurationSafety
    SLOTS = ProcessSlots
    FILES = ProjectFiles
    SETUPTOOLS_PATH = (
        "import os; var = 'SETUPTOOLS_USE_DISTUTILS'; "
        "enabled = os.environ.get(var, 'local') == 'local'; "
        "enabled and __import__('_distutils_hack').add_shim();"
    )

    PYTHON_SUFFIXES = frozenset({".py", ".pyi", ".pyc", ".so", ".pyd", ".zip", ".pth"})
    PYTHON_CONFIG = frozenset(
        {
            "pyproject.toml",
            "setup.cfg",
            "tox.ini",
            ".flake8",
            ".pylintrc",
            "pylintrc",
            "pylintrc.toml",
            ".pylintrc.toml",
            "mypy.ini",
            ".mypy.ini",
            "mypy",
            ".ruff.toml",
            "ruff.toml",
            ".black",
            "black",
            "config",
        }
    )

    FRONTEND_CONFIG = frozenset(
        {
            "package.json",
            ".prettierignore",
            ".editorconfig",
            ".eslintignore",
            ".gitignore",
        }
    )

    FRONTEND_PREFIXES = (
        "tsconfig",
        "eslint.config.",
        ".eslintrc",
        ".prettierrc",
        "prettier.config.",
        "nuxt.config.",
    )

    CONFIG_NAMES = PYTHON_CONFIG | FRONTEND_CONFIG
    BYTE_LIMIT = 512 * 1024 * 1024
    FILE_LIMIT = 25000

    def __init__(self, settings: QualityConfig) -> None:
        self.settings = settings
        self.slots = self.SLOTS()
        self.python = any(
            tool.name in PYTHON_ANALYZERS for tool in settings.enabled_tools
        )
        self.frontend = any(
            tool.name in FRONTEND_ANALYZERS for tool in settings.enabled_tools
        )

        self.safety = self.CONFIGURATION_SAFETY(settings, self.frontend)

    def identity(self, project: ProjectSettings, source: str) -> str | None:
        try:
            return self._capture(project, source)
        except (OSError, ValueError, RuntimeError):
            return None

    def _capture(self, project: ProjectSettings, source: str) -> str | None:
        if (
            project.prepares_nuxt
            or not self._supported()
            or (project.path / "__init__.py").exists()
            or any(
                os.environ.get(name) for name in ("MYPYPATH", "PYTHONHOME", "PYLINTRC")
            )
            or (self.frontend and os.environ.get("NODE_OPTIONS"))
        ):
            return None
        return self._identity(project, source)

    def _supported(self) -> bool:
        for name in ("sitecustomize", "usercustomize"):
            module = sys.modules.get(name)
            if module is not None:
                source = getattr(module, "__file__", None)
                if not source or Path(source).parent != Path(
                    sysconfig.get_path("stdlib")
                ):
                    return False
        names = {tool.name for tool in self.settings.enabled_tools}
        if names.difference((*PYTHON_ANALYZERS, *FRONTEND_ANALYZERS)):
            return False
        if "ruff" in names and importlib.util.find_spec("ruff") is None:
            return False
        if "flake8" not in names:
            return True
        return all(
            point.value.startswith(("flake8.plugins.", "flake8_functions.", "mccabe:"))
            for point in entry_points(group="flake8.extension")
        )

    def _identity(self, project: ProjectSettings, source: str) -> str | None:
        digest = hashlib.sha256(
            json.dumps(
                [
                    __version__,
                    sys.version,
                    sys.executable,
                    self.slots.workers,
                    sys.path,
                    dict(os.environ),
                    asdict(self.settings),
                    source,
                ],
                sort_keys=True,
            ).encode()
        )
        paths = set()
        for path in self._inputs(project):
            paths.add(path)
            if len(paths) > self.FILE_LIMIT:
                return None
        size = 0
        resolved: dict[Path, Path] = {}
        for path in sorted(paths, key=str):
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or os.name == "nt":
                target = path.resolve(strict=True)
                info = target.stat()
            else:
                parent = path.parent
                if parent not in resolved:
                    resolved[parent] = parent.resolve(strict=True)
                target = resolved[parent] / path.name
            size += info.st_size
            if size > self.BYTE_LIMIT:
                return None
            digest.update(str(path).encode())
            digest.update(b"\0")
            digest.update(str(target).encode())
            digest.update(b"\0")
            digest.update(str(info.st_mode).encode())
            digest.update(b"\0")
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode):
                return None
            content = self._input_digest(path)
            if content is None:
                return None
            digest.update(content)
        return digest.hexdigest()

    def _input_digest(self, path: Path) -> bytes | None:
        configuration = self._configuration(path)
        startup = path.suffix == ".pth"
        if not configuration and not startup:
            return self.FILES.content_digest(path)
        limit = 1024 if startup else 1024 * 1024
        with path.open("rb") as stream:
            data = stream.read(limit + 1)
        if len(data) > limit:
            return None
        if configuration and not self.safety.reusable(path, data):
            return None
        if startup and data.decode().strip() != self.SETUPTOOLS_PATH:
            return None
        return hashlib.sha256(data).digest()

    def _inputs(self, project: ProjectSettings) -> Iterator[Path]:
        yield Path(sys.executable).resolve()
        environment = Path(sys.executable).parent.parent / "pyvenv.cfg"
        if environment.is_file():
            yield environment
        files = self.FILES(project)
        for path in files.context_inputs():
            if path.is_dir():
                yield path
                if self.frontend and path != project.path:
                    yield from self._modules(path)
                continue
            if (
                path.suffix in self.PYTHON_SUFFIXES
                or (self.frontend and path.suffix in FRONTEND_INPUT_SUFFIXES)
                or self._configuration(path)
            ):
                if path.is_symlink() and not path.resolve().is_relative_to(
                    project.path
                ):
                    raise ValueError("External linked project dependency")
                yield path
        for parent in (project.path, *project.path.parents, Path.home()):
            yield from self._configurations(parent)
        config = (
            project.path
            / Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser()
        )
        for directory in (
            Path.home() / ".config",
            Path.home() / ".config/mypy",
            config,
            config / "ruff",
            config / "mypy",
            config / "pylint",
        ):
            yield from self._configurations(directory)
        yield from self._configurations(Path("/etc"))
        yield from self._python_files(project)
        if self.frontend:
            yield from self._frontend_files(project)

    def _python_files(self, project: ProjectSettings) -> Iterator[Path]:
        roots = {
            Path(path).resolve()
            for path in (
                *sys.path[1:],
                sysconfig.get_path("stdlib"),
                site.getusersitepackages(),
                *os.environ.get("PYTHONPATH", "").split(os.pathsep),
            )
            if path
        }
        for root in sorted(roots):
            if root == project.path:
                continue
            if root.is_file():
                yield root
            elif root.is_dir():
                yield from self._runtime_files(root, python=True)

    def _frontend_files(self, project: ProjectSettings) -> Iterator[Path]:
        executable = shutil.which("node")
        if executable is None:
            raise ValueError("Node.js identity unavailable")
        yield Path(executable).resolve()
        roots = {project.path}
        for tool in self.settings.enabled_tools:
            if tool.name in FRONTEND_ANALYZERS and "tool_root" in tool.options:
                roots.add(Path(cast(str, tool.options["tool_root"])))
        for root in sorted(roots):
            yield from self._modules(root)

    def _modules(self, root: Path) -> Iterator[Path]:
        modules = root / "node_modules"
        if modules.is_symlink():
            raise ValueError("Linked frontend environment")
        if modules.is_dir():
            yield from self._runtime_files(modules, python=False)

    def _configurations(self, root: Path) -> Iterator[Path]:
        for name in sorted(self.CONFIG_NAMES):
            path = root / name
            if path.is_file() and self._configuration(path):
                yield path
        if self.frontend and root.is_dir():
            for path in root.iterdir():
                if (
                    path.name.startswith(
                        (
                            ".prettierrc",
                            "prettier.config.",
                            ".eslintrc",
                            "eslint.config.",
                        )
                    )
                    and path.is_file()
                ):
                    yield path

    def _runtime_files(self, root: Path, *, python: bool) -> Iterator[Path]:
        for parent, directories, names in os.walk(
            root, followlinks=False, onerror=self._dependency_error
        ):
            directory = Path(parent)
            yield directory
            directories[:] = sorted(
                name for name in directories if name not in {"__pycache__", ".git"}
            )
            if any((directory / name).is_symlink() for name in directories):
                raise ValueError("Linked dependency directory")
            for name in sorted(names):
                path = directory / name
                if (
                    not python
                    or path.suffix in self.PYTHON_SUFFIXES
                    or name
                    in {"METADATA", "entry_points.txt", "direct_url.json", "RECORD"}
                ):
                    if (
                        path.is_symlink()
                        and not path.resolve().is_relative_to(root)
                        and not path.is_relative_to(Path(sysconfig.get_path("stdlib")))
                    ):
                        raise ValueError("External linked runtime dependency")
                    yield path

    def _dependency_error(self, error: OSError) -> None:
        raise error

    def _configuration(self, path: Path) -> bool:
        return (self.python and path.name in self.PYTHON_CONFIG) or (
            self.frontend
            and (
                path.name in self.FRONTEND_CONFIG
                or path.name.startswith(self.FRONTEND_PREFIXES)
            )
        )
