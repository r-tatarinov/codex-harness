from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    token: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$")


class SessionInfo(BaseModel):
    version: str
    mode: Literal["init", "ui", "global"]
    project_id: str
