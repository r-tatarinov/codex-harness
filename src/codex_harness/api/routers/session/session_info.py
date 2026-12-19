from typing import Literal

from pydantic import BaseModel


class SessionInfo(BaseModel):
    version: str
    mode: Literal["init", "ui", "global"]
    project_id: str
