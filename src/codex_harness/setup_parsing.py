import json
from dataclasses import asdict
from pathlib import Path

from .checks.config.serialization import toml_value
from .checks.projects.parsing import parse_project, selected_analyzers
from .checks.projects.schema import ProjectSettings


def project_text(settings: ProjectSettings) -> str:
    values = asdict(settings)
    values.pop("root")
    lines = ["schema_version = 1"]
    for key, value in values.items():
        if key not in {"rules", "limits"}:
            lines.append(
                f"{key} = {toml_value(list(value) if isinstance(value, tuple) else value)}"
            )
    for key in ("rules", "limits"):
        lines.extend(("", f"[{key}]"))
        for name, value in values[key].items():
            lines.append(f"{json.dumps(name)} = {toml_value(value)}")
    return "\n".join(lines) + "\n"


def project_settings(
    root: Path,
    arguments: dict,
    existing: ProjectSettings | None,
    languages: tuple[str, ...],
) -> ProjectSettings:
    if existing is not None:
        values = asdict(existing)
        values.pop("root")
    else:
        values = {"languages": languages, "analyzers": selected_analyzers(languages)}
    for key in ("languages", "analyzers", "profile", "prepare_nuxt"):
        if arguments.get(key) is not None:
            value = arguments[key]
            values[key] = (
                value.split(",") if key in {"languages", "analyzers"} else value
            )
    if (
        existing is None
        and arguments.get("languages")
        and not arguments.get("analyzers")
    ):
        values["analyzers"] = selected_analyzers(tuple(values["languages"]))
    for key in ("languages", "analyzers", "exclude", "policy_files"):
        if key in values:
            values[key] = list(values[key])
    return parse_project(root, {"schema_version": 1, **values})
