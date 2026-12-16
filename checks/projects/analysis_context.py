import configparser
import hashlib
import importlib.util
import json
import os
import shutil
import site
import stat
import sys
import sysconfig
import tomllib
from collections.abc import Iterator
from dataclasses import asdict
from importlib.metadata import entry_points
from pathlib import Path
from typing import cast

from ... import __version__
from ..analyzers.process import ProcessSlots
from ..config.schema import QualityConfig
from .files import ProjectFiles
from .schema import (
    FRONTEND_ANALYZERS,
    FRONTEND_INPUT_SUFFIXES,
    PYTHON_ANALYZERS,
    ProjectSettings,
)


class AnalysisContext:
    SLOTS = ProcessSlots
    FILES = ProjectFiles
    SETUPTOOLS_PATH = (
        "import os; var = 'SETUPTOOLS_USE_DISTUTILS'; "
        "enabled = os.environ.get(var, 'local') == 'local'; "
        "enabled and __import__('_distutils_hack').add_shim();"
    )
    EXTERNAL_OPTIONS = frozenset(
        {
            "init-hook",
            "load-plugins",
            "plugins",
            "extend",
            "extends",
            "references",
            "mypy-path",
            "python-executable",
            "source-roots",
            "extension-pkg-allow-list",
            "extension-pkg-whitelist",
            "unsafe-load-any-extension",
            "enable-all-extensions",
            "custom-typeshed-dir",
            "src",
            "namespace-packages",
            "flake8:local-plugins",
            "typeroots",
            "baseurl",
            "paths",
            "rootdirs",
        }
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
        self.configured = {
            tool.name for tool in settings.enabled_tools if tool.use_project_config
        }
        self.slots = self.SLOTS()
        self.python = any(
            tool.name in PYTHON_ANALYZERS for tool in settings.enabled_tools
        )
        self.frontend = any(
            tool.name in FRONTEND_ANALYZERS for tool in settings.enabled_tools
        )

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
        for path in sorted(paths):
            info = path.stat()
            size += info.st_size
            if size > self.BYTE_LIMIT:
                return None
            digest.update(str(path).encode())
            digest.update(b"\0")
            digest.update(str(path.resolve(strict=True)).encode())
            digest.update(b"\0")
            digest.update(str(info.st_mode).encode())
            digest.update(b"\0")
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode):
                return None
            if self._configuration(path) and (
                info.st_size > 1024 * 1024
                or not self._safe_configuration(path, path.read_bytes())
            ):
                return None
            if path.suffix == ".pth" and (
                info.st_size > 1024 or path.read_text().strip() != self.SETUPTOOLS_PATH
            ):
                return None
            with path.open("rb") as file:
                digest.update(hashlib.file_digest(file, "sha256").digest())
        return digest.hexdigest()

    def _inputs(self, project: ProjectSettings) -> Iterator[Path]:
        yield Path(sys.executable).resolve()
        environment = Path(sys.executable).parent.parent / "pyvenv.cfg"
        if environment.is_file():
            yield environment
        files = self.FILES(project)
        for path in files.context_inputs():
            if (
                path.is_dir()
                or path.suffix in self.PYTHON_SUFFIXES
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
            modules = root / "node_modules"
            if modules.is_symlink():
                raise ValueError("Linked frontend environment")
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

    def _safe_configuration(self, path: Path, data: bytes) -> bool:
        if not self.frontend and not self.configured:
            return True
        if path.name in {".pylintrc", "pylintrc", "pylintrc.toml", ".pylintrc.toml"}:
            return "pylint" not in self.configured
        if path.name in {"mypy", "mypy.ini", ".mypy.ini"} or (
            path.name == "config" and path.parent.name == "mypy"
        ):
            return "mypy" not in self.configured
        if path.name.startswith(
            ("eslint.config.", ".eslintrc.", "nuxt.config.", "prettier.config.")
        ):
            return False
        if path.suffix == ".toml" or path.name in {".black", "black"}:
            return self._toml_configuration(data)
        if path.suffix == ".json":
            return self._safe_values(json.loads(data))
        if path.suffix in {".jsonc", ".yaml", ".yml", ".js", ".cjs", ".mjs"}:
            return False
        if path.name in {".flake8", "setup.cfg", "tox.ini"}:
            return self._ini_configuration(data)
        return path.name != ".prettierrc"

    def _toml_configuration(self, data: bytes) -> bool:
        values = tomllib.loads(data.decode("utf-8"))
        tools = values.get("tool", {})
        if not isinstance(tools, dict):
            return False
        if any(
            tool.name in {"pylint", "mypy"}
            and tool.use_project_config
            and tool.name in tools
            for tool in self.settings.enabled_tools
        ):
            return False
        selected = {
            tool.name: tools[tool.name]
            for tool in self.settings.enabled_tools
            if tool.use_project_config and tool.name in tools
        }
        return self._safe_values(selected if "tool" in values else values)

    def _ini_configuration(self, data: bytes) -> bool:
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(data.decode("utf-8"))
        except configparser.Error:
            return False
        for name in ("mypy", "pylint"):
            if name in self.configured and any(
                section.lower().startswith(name) for section in parser.sections()
            ):
                return False
        if "flake8" not in self.configured:
            return True
        return all(
            self._safe_values({section: dict(parser[section])})
            for section in parser.sections()
            if section.startswith("flake8")
        )

    def _safe_values(self, value: object) -> bool:
        if isinstance(value, dict):
            return all(
                key.replace("_", "-").lower() not in self.EXTERNAL_OPTIONS
                and not (key == "prettier" and isinstance(item, str))
                and self._safe_values(item)
                for key, item in value.items()
            )
        if isinstance(value, list):
            return all(self._safe_values(item) for item in value)
        return True
