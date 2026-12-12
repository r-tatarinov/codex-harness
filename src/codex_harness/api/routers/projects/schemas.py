from pydantic import BaseModel, ConfigDict, Field

from ....doctor.schema import Check
from ...project_schema import Draft, PackageManager, ProjectRef, PythonConfig


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern="^[0-9a-f]{64}$")


class ProjectInfo(ProjectRef):
    version: str
    system: str
    python_version: str
    executable: str
    codex: str | None
    node: str | None
    managers: list[PackageManager]
    configured: bool
    selected: bool
    global_enabled: bool
    standalone: bool
    trusted: bool
    overrides: list[str]
    global_draft: Draft
    inherited: Draft | None
    detected: tuple[str, ...]
    draft: Draft
    defaults: PythonConfig
    checks: list[Check]
