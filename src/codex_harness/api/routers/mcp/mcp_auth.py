from typing import Literal

from pydantic import Field

from codex_harness.api.routers.permissions.permission_scope import PermissionScope
from codex_harness.workspace.project_schema import ExplicitConsent


class McpAuth(PermissionScope):
    server: str = Field(min_length=1, max_length=256)
    operation: Literal["login", "logout"]
    confirmed: ExplicitConsent
