import shutil
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from codex_harness.checks.analyzers.frontend.frontend_dependencies import (
    FrontendDependencies,
)
from codex_harness.checks.analyzers.frontend.frontend_environment import (
    FrontendEnvironment,
)
from codex_harness.checks.analyzers.frontend_catalog import CONFIGURATIONS

from .project_schema import PackageManager
from .python_config import PythonConfig


class ToolEnvironment:
    FRONTEND_ENVIRONMENT = FrontendEnvironment

    def __init__(self) -> None:
        managers: tuple[PackageManager, ...] = ("npm", "pnpm", "yarn")
        self.codex = shutil.which("codex")
        environment = self.FRONTEND_ENVIRONMENT(Path.home())
        self.node = environment.executable("node")
        self.managers = [name for name in managers if environment.executable(name)]

    def node_version(self) -> str | None:
        if not self.node or not Path(self.node).is_absolute():
            return None
        try:
            result = subprocess.run(
                [self.node, "--version"],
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
        self, name: str, dependencies: FrontendDependencies, python: PythonConfig
    ) -> dict[str, str | None]:
        if name in CONFIGURATIONS:
            python_packages = (name, *(python.tools[name].plugins or ()))
            return {key: self._python_version(key) for key in python_packages}
        settings = dependencies.settings
        packages = dependencies.tool_packages(name)
        environment = dependencies.environment
        root = environment.resolve(packages)
        versions = {}
        for key in sorted(packages):
            directory = settings.path if key == "nuxt" else root
            versions[key] = environment.version(directory, key)
        return versions

    def _python_version(self, package: str) -> str | None:
        try:
            return version(package)
        except PackageNotFoundError:
            return None
