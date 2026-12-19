from pydantic import BaseModel, ConfigDict

from codex_harness.agent.mcp.mcp_target import McpTarget
from codex_harness.agent.mcp.mcp_values import McpValues


class McpOverride(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    target: McpTarget
    values: McpValues
