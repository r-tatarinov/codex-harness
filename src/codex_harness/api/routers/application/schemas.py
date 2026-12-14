from typing import Literal

from pydantic import BaseModel, ConfigDict


class OpenApplication(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cwd: str | None = None


class ApplicationAction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    confirmed: bool


class LauncherAction(ApplicationAction):
    action: Literal["install", "remove"]
