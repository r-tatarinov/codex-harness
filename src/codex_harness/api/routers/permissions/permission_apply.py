from pydantic import Field

from codex_harness.api.routers.permissions.permission_preview import PermissionPreview
from codex_harness.workspace.project_schema import ExplicitConsent


class PermissionApply(PermissionPreview):
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    confirmed: ExplicitConsent
