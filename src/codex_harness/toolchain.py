import json
import tempfile
from pathlib import Path

from .checks.analyzers.catalog import frontend_tools
from .checks.analyzers.frontend.environment import FrontendEnvironment
from .checks.analyzers.frontend.installation import (
    install_dependencies,
    probe,
    required_packages,
)
from .checks.analyzers.frontend.process import NodeProcess
from .checks.locking import FileLock
from .checks.projects.schema import FRONTEND_ANALYZERS, LANGUAGES, ProjectSettings
from .checks.storage import AtomicFile


class SharedToolchain:
    def __init__(self) -> None:
        self.root = FrontendEnvironment(Path.home()).shared
        self.settings = ProjectSettings(
            str(self.root), languages=LANGUAGES, analyzers=FRONTEND_ANALYZERS
        )

    def plan(self) -> dict[str, object]:
        environment = FrontendEnvironment(self.root)
        return {
            "root": str(self.root),
            "packages": required_packages(self.settings),
            "manager": "npm",
            "node": environment.executable("node"),
            "npm": environment.executable("npm"),
            "execution": "Download and run upstream npm tools in the Harness directory. Projects and Node.js are not modified.",
            "licenses": "Upstream packages retain their own licenses. SonarJS includes Sonar Source-Available terms: https://www.sonarsource.com/license/ssal/",
        }

    def install(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.resolve() != self.root:
            raise ValueError("Symlinked shared tool directory is unsupported")
        with FileLock(self.root / "installation.lock").held(blocking=False):
            manifest = AtomicFile(self.root / "package.json")
            if not manifest.path.exists():
                manifest.write_text(
                    json.dumps({"name": "codex-harness-tools", "private": True}) + "\n",
                    exclusive=True,
                )
            install_dependencies(
                self.root, "npm", required_packages(self.settings), quiet=False
            )
            self.verify()
            environment = FrontendEnvironment(self.root)
            AtomicFile(self.root / "runtime.json").write_json(
                {name: environment.executable(name) for name in ("node", "npm")}
            )

    def verify(self) -> None:
        with tempfile.TemporaryDirectory(prefix="harness-tools-probe-") as temporary:
            root = Path(temporary).resolve()
            (root / "probe.ts").write_text("export {};\n", encoding="utf-8")
            (root / "tsconfig.json").write_text(
                '{"files":["probe.ts"]}\n', encoding="utf-8"
            )
            settings = ProjectSettings(
                str(root), languages=LANGUAGES, analyzers=FRONTEND_ANALYZERS
            )
            for tool in frontend_tools(settings, project_eslint=False).values():
                probe(NodeProcess(), tool)
