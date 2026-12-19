from codex_harness.doctor.check import Check
from codex_harness.workspace.draft import Draft
from codex_harness.workspace.project_ref import ProjectRef
from codex_harness.workspace.project_schema import PackageManager
from codex_harness.workspace.python_config import PythonConfig


class ProjectInfo(ProjectRef):
    version: str
    system: str
    python_version: str
    executable: str
    codex: str | None
    node: str | None
    managers: list[PackageManager]
    configured: bool
    global_enabled: bool
    standalone: bool
    trusted: bool
    overrides: list[str]
    inherited: Draft | None
    detected: tuple[str, ...]
    draft: Draft
    defaults: PythonConfig
    checks: list[Check]
