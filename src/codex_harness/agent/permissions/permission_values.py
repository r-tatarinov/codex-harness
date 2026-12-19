from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from codex_harness.agent.permissions.granular_approval import GranularApproval

BUILTIN_SANDBOXES = {
    ":read-only": "read-only",
    ":workspace": "workspace-write",
    ":danger-full-access": "danger-full-access",
}


class PermissionValues(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    approval_policy: (
        Literal["on-request", "never", "untrusted"] | GranularApproval | None
    ) = None
    approvals_reviewer: Literal["user", "auto_review"] | None = None
    default_permissions: str | None = Field(default=None, min_length=1)

    @classmethod
    def from_config(cls, config: dict) -> Self:
        values = {
            key: config[key] for key in cls.model_fields if config.get(key) is not None
        }
        if "default_permissions" not in values and config.get("sandbox_mode"):
            values["default_permissions"] = next(
                key
                for key, mode in BUILTIN_SANDBOXES.items()
                if mode == config["sandbox_mode"]
            )
        return cls.model_validate(values)

    @field_validator("approvals_reviewer", mode="before")
    @classmethod
    def reviewer(cls, value: object) -> object:
        return "auto_review" if value == "guardian_subagent" else value
