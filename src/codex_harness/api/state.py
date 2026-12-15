from typing import Literal

from pydantic import BaseModel

from ..doctor.schema import Check, DoctorStatus
from .project_schema import Draft


class DiagnosticsReport(BaseModel):
    result: DoctorStatus
    checks: tuple[Check, ...]


class Preview(BaseModel):
    id: str
    diffs: dict[str, str]
    digest: str | None
    packages: tuple[str, ...]
    package_manager: str | None
    warnings: list[str]
    blockers: list[str]
    package_files: list[str]
    required_actions: list[str]
    requires_execution: bool
    changes_python: bool


class Operation(BaseModel, frozen=True):
    status: Literal["idle", "running", "failed", "completed"] = "idle"
    global_scope: bool = False
    steps: tuple[str, ...] = ()
    error: str | None = None
    digest: str | None = None
    report: DiagnosticsReport | None = None
    disable: bool = False
    pending_draft: Draft | None = None
