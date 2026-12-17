from pydantic import Field

from ...agent.permission_schema import PermissionValues
from ...project_schema import ExplicitConsent
from ..agent.schemas import WorkspaceScope


class PermissionScope(WorkspaceScope):
    thread: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")


class PermissionPreview(PermissionScope):
    values: PermissionValues


class PermissionApply(PermissionPreview):
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    confirmed: ExplicitConsent
