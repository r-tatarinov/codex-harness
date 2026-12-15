import hashlib
import json
from collections.abc import Collection
from pathlib import Path

from codex_harness.checks.config.table import ConfigurationTable

from ..config.parsing import boolean, positive_integer, string_list
from .schema import (
    LIST_FIELDS,
    PYTHON_ANALYZERS,
    RECOMMENDED_ANALYZERS,
    ProjectSettings,
)


class ProjectConfiguration:
    table = ConfigurationTable()

    def __init__(self, root: Path) -> None:
        self.root = root

    def parse_project(
        self, raw: dict, *, global_scope: bool = False
    ) -> ProjectSettings:
        allowed = set(ProjectSettings.__dataclass_fields__) - {"root"}
        self.table.reject_unknown(raw, allowed | {"schema_version"}, "project")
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
        result = ProjectSettings(str(self.root.resolve()), **values)
        result.validate(global_scope=global_scope)
        return result

    def approval_path(self, state_root: Path) -> Path:
        key = hashlib.sha256(str(self.root).encode()).hexdigest()
        return state_root / "projects" / f"{key}.json"

    @staticmethod
    def policy_identity(value: object) -> str:
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()

    @staticmethod
    def declared_packages(raw: dict) -> dict:
        if not isinstance(raw, dict):
            raise TypeError("package.json must be an object")
        regular = raw.get("dependencies", {})
        development = raw.get("devDependencies", {})
        if not isinstance(regular, dict) or not isinstance(development, dict):
            raise TypeError("package.json dependencies must be objects")
        return regular | development

    @staticmethod
    def selected_analyzers(
        languages: Collection[str], pool: Collection[str] = RECOMMENDED_ANALYZERS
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
