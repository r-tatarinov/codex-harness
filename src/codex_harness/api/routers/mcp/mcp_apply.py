from pydantic import Field

from codex_harness.api.routers.mcp.mcp_change import McpChange
from codex_harness.workspace.project_schema import ExplicitConsent


class McpApply(McpChange):
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    confirmed: ExplicitConsent
