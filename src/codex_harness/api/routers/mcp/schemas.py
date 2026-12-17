from typing import Literal

from pydantic import Field

from ...agent.mcp_schema import McpEdit
from ...project_schema import ExplicitConsent
from ..permissions.schemas import PermissionScope


class McpChange(PermissionScope, McpEdit):
    pass


class McpApply(McpChange):
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    confirmed: ExplicitConsent


class McpCatalog(PermissionScope):
    server: str | None = Field(default=None, min_length=1, max_length=256)


class McpAction(PermissionScope):
    confirmed: ExplicitConsent


class McpAuth(PermissionScope):
    server: str = Field(min_length=1, max_length=256)
    operation: Literal["login", "logout"]
    confirmed: ExplicitConsent
