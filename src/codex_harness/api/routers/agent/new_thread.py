from pydantic import Field

from codex_harness.agent.mcp.mcp_override import McpOverride
from codex_harness.agent.permissions.access_mode import AccessMode
from codex_harness.api.routers.agent.workspace_scope import WorkspaceScope


class NewThread(WorkspaceScope):
    mcp: list[McpOverride] = Field(default_factory=list, max_length=100)
    access: AccessMode | None = None
    confirmed: bool = False
    profile: str = Field(default="inherit", min_length=1, max_length=64)
