from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PromptCategories(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    sandbox_approval: bool
    rules: bool
    mcp_elicitations: bool
    request_permissions: bool = False
    skill_approval: bool = False


class GranularApproval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    granular: PromptCategories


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


BUILTIN_SANDBOXES = {
    ":read-only": "read-only",
    ":workspace": "workspace-write",
    ":danger-full-access": "danger-full-access",
}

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


@dataclass
class PermissionSnapshot:
    path: Path
    previous: str
    revision: str
    version: str | None
    values: dict
    effective: dict
    sources: dict
    profiles: list[dict]
    requirements: dict
    warnings: list[str]
    native: dict


@dataclass
class PermissionRuntime:
    thread: dict
    turn: dict
    revision: str
