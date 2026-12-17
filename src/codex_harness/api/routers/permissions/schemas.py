from pydantic import Field

from ...agent.permission_schema import AccessMode, PermissionValues
from ...project_schema import ExplicitConsent
from ..agent.schemas import WorkspaceScope


class PermissionScope(WorkspaceScope):
    thread: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")


class PermissionRead(PermissionScope):
    draft: bool = False


class PermissionPreview(PermissionScope):
    values: PermissionValues
    mode: AccessMode | None = None


class PermissionApply(PermissionPreview):
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    confirmed: ExplicitConsent
