import json
import tempfile
from dataclasses import replace
from pathlib import Path

from codex_harness.checks.analyzers.frontend.frontend_dependencies import (
    FrontendDependencies,
)
from codex_harness.checks.analyzers.frontend.frontend_environment import (
    FrontendEnvironment,
)
from codex_harness.checks.analyzers.frontend.node_process import NodeProcess
from codex_harness.checks.analyzers.frontend.packages import PACKAGE_PINS
from codex_harness.checks.analyzers.frontend.project_packages import ProjectPackages
from codex_harness.checks.analyzers.frontend_catalog import FrontendCatalog
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.file_lock import FileLock
from codex_harness.checks.projects.project_settings import (
    FRONTEND_ANALYZERS,
    LANGUAGES,
    ProjectSettings,
)


class SharedToolchain:
    ATOMIC_FILE = AtomicFile
    FRONTEND_DEPENDENCIES = FrontendDependencies
    FRONTEND_ENVIRONMENT = FrontendEnvironment
    NODE_PROCESS = NodeProcess
    PROJECT_PACKAGES = ProjectPackages
    CATALOG = FrontendCatalog

    def __init__(self) -> None:
        self.environment = self.FRONTEND_ENVIRONMENT(Path.home())
        self.root = self.environment.shared
        self.settings = ProjectSettings(
            str(self.root), languages=LANGUAGES, analyzers=FRONTEND_ANALYZERS
        )
        self._runtime = self.ATOMIC_FILE(self.root / "runtime.json")
        self._installer = self.PROJECT_PACKAGES(self.root)
        self._process = self.NODE_PROCESS()
        dependencies = self.FRONTEND_DEPENDENCIES(self.settings)
        self.packages = dependencies.required_packages()

    def dependencies(
        self, settings: ProjectSettings
    ) -> tuple[str | None, tuple[str, ...]]:
        if not settings.frontend_analyzers:
            return (None, ())
        return ("npm", self._pending())

    def plan(self) -> dict[str, object]:
        return {
            "root": str(self.root),
            "packages": self.packages,
            "manager": "npm",
            "node": self.environment.executable("node"),
            "npm": self.environment.executable("npm"),
            "execution": "Download and run upstream npm tools in the Harness directory. Projects and Node.js are not modified.",
            "licenses": "Upstream packages retain their own licenses. SonarJS includes Sonar Source-Available terms: https://www.sonarsource.com/license/ssal/",
        }

    def install(
        self, *, quiet: bool = False, settings: ProjectSettings | None = None
    ) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.resolve() != self.root:
            raise ValueError("Symlinked shared tool directory is unsupported")
        with FileLock(self.root / "installation.lock").held(blocking=False):
            manifest = self.ATOMIC_FILE(self.root / "package.json")
            if not manifest.path.exists():
                manifest.write_text(
                    json.dumps({"name": "codex-harness-tools", "private": True}) + "\n",
                    exclusive=True,
                )
            self._installer.install_dependencies("npm", self.packages, quiet=quiet)
            self.verify(settings)
            self._runtime.write_json(
                {name: self.environment.executable(name) for name in ("node", "npm")}
            )

    def verify(self, settings: ProjectSettings | None = None) -> None:
        if not self.environment.executable("node"):
            raise RuntimeError(
                "The selected frontend analyzers need Node.js. Install it separately or select Python tools only."
            )
        if self._pending():
            raise RuntimeError(
                "Shared frontend tools are missing or outdated. Approve their installation in Global settings or run codex-harness init --global --install-deps."
            )
        with tempfile.TemporaryDirectory(prefix="harness-tools-probe-") as temporary:
            root = Path(temporary).resolve()
            (root / "probe.ts").write_text("export {};\n", encoding="utf-8")
            (root / "tsconfig.json").write_text(
                '{"files":["probe.ts"]}\n', encoding="utf-8"
            )
            sample = replace(settings or self.settings, root=str(root))
            catalog = self.CATALOG(sample)
            for tool in catalog.tools(project_eslint=False).values():
                if tool.enabled:
                    self._process.probe(tool)

    def _pending(self) -> tuple[str, ...]:
        for name, version in PACKAGE_PINS.items():
            if self.environment.version(self.root, name) != version:
                return self.packages
        return ()
