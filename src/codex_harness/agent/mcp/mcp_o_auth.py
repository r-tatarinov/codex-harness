from pydantic import BaseModel, ConfigDict, Field


class McpOAuth(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    client_id: str | None = None
    client_secret: str | None = None
    callback_url: str | None = None
    callback_port: int | None = Field(default=None, ge=1, le=65535)
