from typing import Literal

from pydantic import BaseModel, ConfigDict


class OpenApplication(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cwd: str | None = None
    mode: Literal["init", "ui", "global"] = "ui"


class ApplicationAction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    confirmed: bool


class LauncherAction(ApplicationAction):
    action: Literal["install", "remove"]


class StartupAction(ApplicationAction):
    enabled: bool
