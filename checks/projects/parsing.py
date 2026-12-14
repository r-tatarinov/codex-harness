import hashlib
import json
from collections.abc import Collection
from dataclasses import asdict
from pathlib import Path

from ..config.parsing import boolean, positive_integer, reject_unknown, string_list
from .schema import (
    FRONTEND_ANALYZERS,
    LANGUAGES,
    METRIC_LIMITS,
    PYTHON_ANALYZERS,
    RECOMMENDED_ANALYZERS,
    ProjectSettings,
)

LIST_FIELDS = ("languages", "analyzers", "exclude", "policy_files")


def policy_identity(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def approval_path(root: Path, state_root: Path) -> Path:
    key = hashlib.sha256(str(root).encode()).hexdigest()
    return state_root / "projects" / f"{key}.json"


def declared_packages(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise TypeError("package.json must be an object")
    regular = raw.get("dependencies", {})
    development = raw.get("devDependencies", {})
    if not isinstance(regular, dict) or not isinstance(development, dict):
        raise TypeError("package.json dependencies must be objects")
    return regular | development


def project_values(settings: ProjectSettings) -> dict:
    values = asdict(settings)
    values.pop("root")
    for key in LIST_FIELDS:
        values[key] = list(values[key])
    return values


def parse_project(
    root: Path, raw: dict, *, global_scope: bool = False
) -> ProjectSettings:
    allowed = set(ProjectSettings.__dataclass_fields__) - {"root"}
    reject_unknown(raw, allowed | {"schema_version"}, "project")
    if type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
        raise ValueError("Project schema_version must be 1")
    values = {key: value for key, value in raw.items() if key != "schema_version"}
    for key in LIST_FIELDS:
        if key in values:
            values[key] = string_list(values[key], key)
    for key in ("file_timeout", "project_timeout", "stop_attempts"):
        if key in values:
            positive_integer(values[key], key)
    if "prepare_nuxt" in values:
        boolean(values["prepare_nuxt"], "prepare_nuxt")
    result = ProjectSettings(str(root.resolve()), **values)
    validate_project(result, global_scope=global_scope)
    return result


def validate_project(result: ProjectSettings, *, global_scope: bool = False) -> None:
    if result.profile not in {"strict", "recommended", "custom"}:
        raise ValueError("Unknown profile")
    if set(result.languages).difference(LANGUAGES):
        raise ValueError("Unknown language")
    supported = {*PYTHON_ANALYZERS, *FRONTEND_ANALYZERS}
    if set(result.analyzers) - supported:
        raise ValueError("Unknown analyzer")
    if global_scope:
        validate_global(result)
    elif "tsc" in result.analyzers and "vue-tsc" in result.analyzers:
        raise ValueError("Select tsc or vue-tsc, not both")
    validate_rule_overrides(result)


def validate_global(settings: ProjectSettings) -> None:
    if settings.languages != LANGUAGES or not settings.analyzers:
        raise ValueError(
            "Global setup detects all stacks and requires at least one analyzer"
        )
    if settings.prepare_nuxt or settings.policy_files:
        raise ValueError("Nuxt preparation and policy files require project setup")


def validate_rule_overrides(result: ProjectSettings) -> None:
    if not isinstance(result.rules, dict) or not isinstance(result.limits, dict):
        raise TypeError("rules and limits must be tables")
    for name, value in result.limits.items():
        if name not in METRIC_LIMITS:
            raise ValueError(f"Unknown metric limit: {name}")
        positive_integer(value, f"limits.{name}")
    if result.rules and result.profile != "custom":
        raise ValueError("Rule overrides require the custom profile")


def selected_analyzers(
    languages: Collection[str],
    pool: Collection[str] = RECOMMENDED_ANALYZERS,
) -> tuple[str, ...]:
    stack = set(languages)
    names = set(PYTHON_ANALYZERS) if "python" in stack else set()
    if stack - {"python"}:
        names.update(("eslint", "prettier"))
    if stack & {"vue", "nuxt"}:
        names.add("vue-tsc")
    elif "typescript" in stack:
        names.add("tsc")
    return tuple(name for name in pool if name in names)
