from codex_harness.api.routers.permissions.permission_scope import PermissionScope
from codex_harness.workspace.project_schema import ExplicitConsent


class McpAction(PermissionScope):
    confirmed: ExplicitConsent
