import subprocess
from pathlib import Path

from ..checks.analyzers.frontend.process import NodeProcess
from ..checks.config import CONFIG_PATH, HARNESS_ROOT
from ..checks.projects.global_policy import GlobalPolicy
from ..toolchain import SharedToolchain
from .configuration import HookConfigurationInspector, QualityConfigurationInspector
from .installation import InstallationInspector
from .project import ProjectInspector
from .schema import Check, Installation, Report
from .smoke import RuntimeSmoke, StorageProbe


class HarnessDoctor:
    GLOBAL_POLICY = GlobalPolicy
    SHARED_TOOLS = SharedToolchain
    HOOKS = HookConfigurationInspector
    RUNTIME = RuntimeSmoke

    def __init__(self) -> None:
        self.installation = InstallationInspector()
        self.quality = QualityConfigurationInspector()
        self.project = ProjectInspector(NodeProcess())
        self.storage = StorageProbe()

    def run(self, cwd: Path | None) -> Report:
        installation, checks = self.installation.inspect()
        quality_check, quality = self.quality.inspect(CONFIG_PATH)
        if cwd is None:
            checks.extend(self._global_checks())
        elif quality is not None:
            checks.extend(self.project.inspect(cwd, quality))
        hooks = self.HOOKS(cwd, installation)
        checks.extend(hooks.inspect())
        checks.append(quality_check)
        checks.append(self._check_storage())
        checks.extend(self._check_runtime(installation, checks))
        return Report(tuple(checks))

    def _global_checks(self) -> list[Check]:
        policy = self.GLOBAL_POLICY(HARNESS_ROOT)
        if not policy.enabled:
            return [
                Check("Global policy", "UNKNOWN", "Global setup has not been applied")
            ]
        try:
            settings = policy.load(Path.home())
            checks = [Check("Global policy", "PASS", policy.verify())]
        except (OSError, ValueError, TypeError, KeyError) as exc:
            return [Check("Global policy", "FAIL", str(exc))]
        if not settings.frontend_analyzers:
            return checks
        try:
            tools = self.SHARED_TOOLS()
            tools.verify(settings)
            checks.append(Check("Shared frontend tools", "PASS", str(tools.root)))
        except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
            checks.append(Check("Shared frontend tools", "FAIL", str(exc)))
        return checks

    def _check_storage(self) -> Check:
        try:
            return self.storage.run(HARNESS_ROOT / "state")
        except (OSError, ValueError) as exc:
            return Check(
                "State storage",
                "FAIL",
                f"{type(exc).__name__}: check storage permissions",
            )

    def _check_runtime(
        self, installation: Installation, checks: list[Check]
    ) -> list[Check]:
        if any(
            item.status == "FAIL"
            for item in checks
            if item.name in ("Package", "Entry points")
        ):
            return [
                Check("Runtime smoke", "UNKNOWN", "Repair the installed package first")
            ]
        try:
            smoke = self.RUNTIME(installation)
            return smoke.run()
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            subprocess.SubprocessError,
        ) as exc:
            return [Check("Runtime smoke", "FAIL", f"{type(exc).__name__}: {exc}")]
