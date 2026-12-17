from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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


class AppWindow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    workspace: str = Field(pattern="^(global|[0-9a-f]{64})$")
    thread: str = Field(default="", pattern="^[a-zA-Z0-9_-]{0,128}$")
