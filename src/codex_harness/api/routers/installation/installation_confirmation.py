from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from codex_harness.workspace.project_schema import ExplicitConsent


class InstallationConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{32}$")
    action: Literal["save", "verify", "packages", "disable"]
    confirmed: ExplicitConsent
    allow_execution: bool
    confirm_python: bool
    confirm_global: bool = False
