from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator


class McpTarget(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["server", "plugin", "app"] = "server"
    name: str = Field(min_length=1, max_length=256, pattern=r"^[^\x00-\x1f]+$")
    owner: str | None = Field(default=None, min_length=1, max_length=256)

    @model_validator(mode="after")
    def ownership(self) -> "McpTarget":
        if (self.kind == "plugin") != (self.owner is not None):
            raise ValueError("Plugin MCP settings require their plugin identifier")
        return self

    @property
    def path(self) -> list[str]:
        if self.kind == "app":
            return ["apps", self.name]
        if self.kind == "plugin":
            return ["plugins", cast(str, self.owner), "mcp_servers", self.name]
        return ["mcp_servers", self.name]
