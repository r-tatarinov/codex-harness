from codex_harness.api.routers.permissions.permission_scope import PermissionScope


class PermissionRead(PermissionScope):
    draft: bool = False
