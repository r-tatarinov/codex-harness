from pydantic import Field

from codex_harness.api.routers.permissions.permission_scope import PermissionScope


class McpCatalog(PermissionScope):
    server: str | None = Field(default=None, min_length=1, max_length=256)
