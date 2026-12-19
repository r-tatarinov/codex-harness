from typing import Literal

from pydantic import BaseModel

from codex_harness.workspace.diagnostics_report import DiagnosticsReport

from .draft import Draft


class Operation(BaseModel, frozen=True):
    status: Literal["idle", "running", "failed", "completed"] = "idle"
    global_scope: bool = False
    steps: tuple[str, ...] = ()
    error: str | None = None
    digest: str | None = None
    report: DiagnosticsReport | None = None
    disable: bool = False
    pending_draft: Draft | None = None
