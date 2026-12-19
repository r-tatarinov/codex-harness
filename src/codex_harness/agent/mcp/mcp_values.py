from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from codex_harness.agent.mcp.mcp_o_auth import McpOAuth
from codex_harness.agent.mcp.mcp_tool_policy import McpToolPolicy
from codex_harness.agent.mcp.tool_approval import ToolApproval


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

    @model_validator(mode="after")
    def transport(self) -> "McpValues":
        if self.command is not None and self.url is not None:
            raise ValueError("Choose either a stdio command or an HTTP URL")
        return self

    @field_validator("url")
    @classmethod
    def endpoint(cls, value: str | None) -> str | None:
        if value is not None:
            parsed = urlsplit(value)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("An MCP HTTP endpoint must be an HTTP or HTTPS URL")
        return value
