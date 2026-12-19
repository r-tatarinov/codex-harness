from codex_harness.agent.mcp.mcp_edit import McpEdit
from codex_harness.api.routers.permissions.permission_scope import PermissionScope


class McpChange(PermissionScope, McpEdit):
    pass
