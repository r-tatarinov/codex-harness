from typing import Literal, cast
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ToolApproval = Literal["auto", "prompt", "writes", "approve"]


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


class McpToolPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    approval_mode: ToolApproval | None = None
    output_token_limit: int | None = Field(default=None, gt=0)
    enabled: bool | None = None
    approvals_reviewer: Literal["user", "auto_review"] | None = None


class McpOAuth(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    client_id: str | None = None
    client_secret: str | None = None
    callback_url: str | None = None
    callback_port: int | None = Field(default=None, ge=1, le=65535)


class McpValues(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    command: str | None = Field(default=None, min_length=1)
    args: list[str] | None = None
    cwd: str | None = None
    url: str | None = None
    enabled: bool | None = None
    default_tools_enabled: bool | None = None
    env: dict[str, str | None] | None = None
    env_vars: list[str] | None = None
    http_headers: dict[str, str | None] | None = None
    env_http_headers: dict[str, str] | None = None
    bearer_token_env_var: str | None = None
    oauth: McpOAuth | None = None
    scopes: list[str] | None = None
    startup_timeout_sec: float | None = Field(default=None, gt=0)
    tool_timeout_sec: float | None = Field(default=None, gt=0)
    default_tools_approval_mode: ToolApproval | None = None
    enabled_tools: list[str] | None = None
    disabled_tools: list[str] | None = None
    tools: dict[str, McpToolPolicy] | None = None

    @field_validator("url")
    @classmethod
    def endpoint(cls, value: str | None) -> str | None:
        if value is not None:
            parsed = urlsplit(value)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("An MCP HTTP endpoint must be an HTTP or HTTPS URL")
        return value

    @model_validator(mode="after")
    def transport(self) -> "McpValues":
        if self.command is not None and self.url is not None:
            raise ValueError("Choose either a stdio command or an HTTP URL")
        return self


class McpOverride(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    target: McpTarget
    values: McpValues


class McpEdit(McpOverride):
    action: Literal["upsert", "delete", "inherit"] = "upsert"
