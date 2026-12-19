import subprocess
from pathlib import Path

from codex_harness.checks.analyzers.frontend.node_process import NodeProcess
from codex_harness.checks.config import CONFIG_PATH, HARNESS_ROOT
from codex_harness.checks.projects.global_policy import GlobalPolicy
from codex_harness.installation.shared_toolchain import SharedToolchain

from .check import Check
from .hook_configuration_inspector import HookConfigurationInspector
from .installation import Installation
from .installation_inspector import InstallationInspector
from .project_inspector import ProjectInspector
from .quality_configuration_inspector import QualityConfigurationInspector
from .report import Report
from .runtime_smoke import RuntimeSmoke
from .storage_probe import StorageProbe


class HarnessDoctor:
    INSTALLATION_INSPECTOR = InstallationInspector
    NODE_PROCESS = NodeProcess
    PROJECT_INSPECTOR = ProjectInspector
    QUALITY_CONFIGURATION_INSPECTOR = QualityConfigurationInspector
    STORAGE_PROBE = StorageProbe
    GLOBAL_POLICY = GlobalPolicy
    SHARED_TOOLS = SharedToolchain
    HOOKS = HookConfigurationInspector
    RUNTIME = RuntimeSmoke

    def __init__(self) -> None:
        self.installation = self.INSTALLATION_INSPECTOR()
        self.quality = self.QUALITY_CONFIGURATION_INSPECTOR()
        self.project = self.PROJECT_INSPECTOR(self.NODE_PROCESS())
        self.storage = self.STORAGE_PROBE()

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
