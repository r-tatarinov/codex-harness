from typing import Literal

from codex_harness.agent.permissions.permission_values import PermissionValues

AccessMode = Literal["inherit", "read-only", "auto", "full-access"]

ACCESS_MODES = {
    "inherit": PermissionValues(),
    "read-only": PermissionValues(
        approval_policy="on-request",
        approvals_reviewer="user",
        default_permissions=":read-only",
    ),
    "auto": PermissionValues(
        approval_policy="on-request",
        approvals_reviewer="user",
        default_permissions=":workspace",
    ),
    "full-access": PermissionValues(
        approval_policy="never",
        approvals_reviewer="user",
        default_permissions=":danger-full-access",
    ),
}
