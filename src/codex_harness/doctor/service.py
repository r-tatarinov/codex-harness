import subprocess
from pathlib import Path

from ..checks.analyzers.frontend.process import NodeProcess
from ..checks.config import CONFIG_PATH, HARNESS_ROOT
from .configuration import HookConfigurationInspector, QualityConfigurationInspector
from .installation import InstallationInspector
from .project import ProjectInspector
from .schema import Check, Installation, Report
from .smoke import RuntimeSmoke, StorageProbe


class HarnessDoctor:
    def run(self, cwd: Path) -> Report:
        installation, checks = InstallationInspector().inspect()
        quality_check, quality = QualityConfigurationInspector().inspect(CONFIG_PATH)
        if quality is not None:
            checks.extend(ProjectInspector(NodeProcess()).inspect(cwd, quality))
        checks.extend(HookConfigurationInspector(cwd, installation).inspect())
        checks.append(quality_check)
        checks.append(self._check_storage())
        checks.extend(self._check_runtime(installation, checks))
        return Report(tuple(checks))

    def _check_storage(self) -> Check:
        try:
            return StorageProbe().run(HARNESS_ROOT / "state")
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
            return RuntimeSmoke(installation).run()
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            subprocess.SubprocessError,
        ) as exc:
            return [Check("Runtime smoke", "FAIL", f"{type(exc).__name__}: {exc}")]
