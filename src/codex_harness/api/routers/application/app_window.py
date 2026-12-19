from pydantic import BaseModel, ConfigDict, Field


class AppWindow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    workspace: str = Field(pattern="^(global|[0-9a-f]{64})$")
    thread: str = Field(default="", pattern="^[a-zA-Z0-9_-]{0,128}$")
