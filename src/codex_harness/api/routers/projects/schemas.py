from pydantic import BaseModel, ConfigDict, Field

from ....doctor.schema import Check
from ...project_schema import (
    Draft,
    ExplicitConsent,
    PackageManager,
    ProjectRef,
    PythonConfig,
)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern="^(global|[0-9a-f]{64})$")


class ProjectDirectory(BaseModel, strict=True, extra="forbid"):
    path: str = Field(min_length=1, max_length=4096, pattern=r"^[^\x00-\x1f]+$")
    confirmed: ExplicitConsent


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
