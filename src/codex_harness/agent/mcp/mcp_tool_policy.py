from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from codex_harness.agent.mcp.tool_approval import ToolApproval


class McpToolPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    approval_mode: ToolApproval | None = None
    output_token_limit: int | None = Field(default=None, gt=0)
    enabled: bool | None = None
    approvals_reviewer: Literal["user", "auto_review"] | None = None
