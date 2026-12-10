from pathlib import Path

from ..config.parsing import positive_integer, reject_unknown
from .schema import ProjectSettings


def string_list(value: object, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise ValueError(f"{name}: expected non-empty strings")
    if len(set(value)) != len(value):
        raise ValueError(f"{name}: duplicate entries")
    return tuple(value)


def parse_project(root: Path, raw: dict) -> ProjectSettings:
    allowed = set(ProjectSettings.__dataclass_fields__) - {"root"}
    reject_unknown(raw, allowed | {"schema_version"}, "project")
    if raw.get("schema_version") != 1:
        raise ValueError("Project schema_version must be 1")
    if type(raw["schema_version"]) is not int:
        raise ValueError("Project schema_version must be an integer")
    values = {key: value for key, value in raw.items() if key != "schema_version"}
    for key in ("languages", "analyzers", "exclude", "policy_files"):
        if key in values:
            values[key] = string_list(values[key], key)
    for key in ("file_timeout", "project_timeout", "stop_attempts"):
        if key in values:
            positive_integer(values[key], key)
    if type(values.get("prepare_nuxt", False)) is not bool:
        raise ValueError("prepare_nuxt must be boolean")
    result = ProjectSettings(str(root.resolve()), **values)
    validate_project(result)
    return result


def validate_project(result: ProjectSettings) -> None:
    if result.profile not in {"strict", "recommended", "custom"}:
        raise ValueError("Unknown profile")
    if set(result.languages) - {"python", "javascript", "typescript", "vue", "nuxt"}:
        raise ValueError("Unknown language")
    if set(result.analyzers) - {
        "ruff",
        "flake8",
        "pylint",
        "black",
        "mypy",
        "eslint",
        "prettier",
        "tsc",
        "vue-tsc",
    }:
        raise ValueError("Unknown analyzer")
    if "tsc" in result.analyzers and "vue-tsc" in result.analyzers:
        raise ValueError("Select tsc or vue-tsc, not both")
    if not isinstance(result.rules, dict) or not isinstance(result.limits, dict):
        raise TypeError("rules and limits must be tables")
    for name, value in result.limits.items():
        if name not in {
            "max-lines-per-function",
            "complexity",
            "max-statements",
            "max-depth",
            "max-params",
            "max-nested-callbacks",
            "sonarjs/cognitive-complexity",
        }:
            raise ValueError(f"Unknown metric limit: {name}")
        positive_integer(value, f"limits.{name}")
    if result.rules and result.profile != "custom":
        raise ValueError("Rule overrides require the custom profile")


def selected_analyzers(languages: tuple[str, ...]) -> tuple[str, ...]:
    names = ["ruff", "flake8"] if "python" in languages else []
    if set(languages) - {"python"}:
        names.extend(("eslint", "prettier"))
    if set(languages) & {"vue", "nuxt"}:
        names.append("vue-tsc")
    elif "typescript" in languages:
        names.append("tsc")
    return tuple(names)
