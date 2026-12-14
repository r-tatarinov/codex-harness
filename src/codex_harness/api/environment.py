import json
import shutil
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from ..checks.analyzers.catalog import CONFIGURATIONS
from ..checks.analyzers.frontend.environment import FrontendEnvironment
from ..checks.analyzers.frontend.installation import tool_packages
from ..checks.projects.schema import ProjectSettings
from .project_schema import PackageManager, PythonConfig


class ToolEnvironment:
    def __init__(self) -> None:
        managers: tuple[PackageManager, ...] = ("npm", "pnpm", "yarn")
        self.codex = shutil.which("codex")
        environment = FrontendEnvironment(Path.home())
        self.node = environment.executable("node")
        self.managers = [name for name in managers if environment.executable(name)]

    def node_version(self) -> str | None:
        node = self.node
        if not node or not Path(node).is_absolute():
            return None
        try:
            result = subprocess.run(
                [node, "--version"],
                capture_output=True,
                text=True,
                timeout=3,
                check=True,
                cwd=sys.prefix,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return result.stdout.strip()

    def dependency_versions(
        self, name: str, settings: ProjectSettings, python: PythonConfig
    ) -> dict[str, str | None]:
        if name in CONFIGURATIONS:
            python_packages = (name, *(python.tools[name].plugins or ()))
            return {key: self._python_version(key) for key in python_packages}
        packages = tool_packages(name, settings)
        root = FrontendEnvironment(settings.path).resolve(packages)
        versions = {}
        for key in sorted(packages):
            directory = settings.path if key == "nuxt" else root
            versions[key] = self._read_version(
                directory, directory / "node_modules" / key / "package.json"
            )
        return versions

    def _python_version(self, package: str) -> str | None:
        try:
            return version(package)
        except PackageNotFoundError:
            return None

    def _read_version(self, root: Path, path: Path) -> str | None:
        if not path.is_file() or not path.resolve().is_relative_to(root):
            return None
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(manifest, dict) and isinstance(manifest.get("version"), str):
            return manifest["version"]
        return None
