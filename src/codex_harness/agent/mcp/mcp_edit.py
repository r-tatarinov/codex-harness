from typing import Literal

from codex_harness.agent.mcp.mcp_override import McpOverride


class McpEdit(McpOverride):
    action: Literal["upsert", "delete", "inherit"] = "upsert"
