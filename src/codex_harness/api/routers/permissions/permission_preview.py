from codex_harness.agent.permissions.access_mode import AccessMode
from codex_harness.agent.permissions.permission_values import PermissionValues
from codex_harness.api.routers.permissions.permission_scope import PermissionScope


class PermissionPreview(PermissionScope):
    values: PermissionValues
    mode: AccessMode | None = None
