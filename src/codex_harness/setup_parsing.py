import json
import re
import tomllib
from difflib import unified_diff
from pathlib import Path

from .checks.config.serialization import dump_sections, toml_value
from .checks.projects.parsing import parse_project, project_values
from .checks.projects.schema import ProjectSettings
from .hook_parsing import visible_hooks

BEGIN = "<!-- codex-harness:begin -->"
END = "<!-- codex-harness:end -->"
MANAGED_BLOCK = re.compile(
    rf"^{BEGIN}\r?\n.*?^{END}(?P<ending>\r?\n|\Z)", re.MULTILINE | re.DOTALL
)


def instruction_settings(sources: dict[Path, dict]) -> tuple[int, list[str]]:
    config = {}
    for path, values in sources.items():
        if path.name == "config.toml":
            config.update(values)
    limit = config.get("project_doc_max_bytes", 32768)
    if type(limit) is not int or limit < 0:
        raise ValueError("Invalid project_doc_max_bytes")
    names = config.get("project_doc_fallback_filenames", [])
    if not isinstance(names, list) or any(
        not isinstance(name, str) or not name or Path(name).name != name
        for name in names
    ):
        raise ValueError("Expected filenames in project_doc_fallback_filenames")
    return limit, names


def instruction_text(previous: str, template: str) -> str:
    bom = "\ufeff" if previous.startswith("\ufeff") else ""
    text = previous[len(bom) :]
    newline = "\r\n" if "\r\n" in text else "\n"
    block = template.rstrip("\n").replace("\n", newline)
    if "<!-- codex-harness:" not in text:
        if not block:
            return previous
        if text and not text.endswith("\n"):
            return previous + newline + block
        return previous + block + newline
    match = MANAGED_BLOCK.search(text)
    if not match or text.count("<!-- codex-harness:") != 2:
        raise ValueError(
            "Ambiguous Harness markers in AGENTS.md. Review the file before retrying."
        )
    before = text[: match.start()]
    after = text[match.end() :]
    ending = match["ending"]
    if block:
        return bom + before + block + ending + after
    if not ending:
        before = before.removesuffix(newline)
    return bom + before + after


def visible_instructions(text: str) -> str:
    match = MANAGED_BLOCK.search(text.removeprefix("\ufeff"))
    return match.group().rstrip("\r\n") + "\n" if match else ""


def project_text(
    settings: ProjectSettings,
    previous: str | None = None,
    *,
    global_scope: bool = False,
) -> str:
    if (
        previous is not None
        and parse_project(
            settings.path, tomllib.loads(previous), global_scope=global_scope
        )
        == settings
    ):
        return previous
    values = project_values(settings)
    text = settings_text(values)
    if (
        parse_project(settings.path, tomllib.loads(text), global_scope=global_scope)
        != settings
    ):
        raise ValueError("Invalid project settings")
    return text


def settings_text(values: dict) -> str:
    tables = ("rules", "limits")
    lines = ["schema_version = 1"]
    lines.extend(
        f"{key} = {toml_value(value)}"
        for key, value in values.items()
        if key not in tables and key != "python"
    )
    for key in tables:
        if key not in values:
            continue
        lines.extend(("", f"[{key}]"))
        lines.extend(
            f"{json.dumps(name)} = {toml_value(value)}"
            for name, value in values[key].items()
        )
    if "python" in values:
        lines.extend(("", dump_sections(values["python"], "python.").rstrip()))
    return "\n".join(lines) + "\n"


def differences(values: dict, defaults: dict) -> dict:
    changes = {}
    for key, value in values.items():
        original = defaults.get(key)
        if value == original and type(value) is type(original):
            continue
        if isinstance(value, dict) and isinstance(original, dict):
            value = differences(value, original)
            if not value:
                continue
        changes[key] = value
    return changes


def override_text(
    settings: ProjectSettings,
    inherited: ProjectSettings,
    python: dict,
    previous: str | None,
) -> str | None:
    overrides = differences(project_values(settings), project_values(inherited))
    for key in ("analyzers", "languages"):
        if key in overrides and set(overrides[key]) == set(getattr(inherited, key)):
            del overrides[key]
    if overrides.get("rules"):
        overrides["profile"] = settings.profile
    if python:
        overrides["python"] = python
    if not overrides and previous is None:
        return None
    values = {"inherit_global": True, **overrides}
    if previous and tomllib.loads(previous) == {"schema_version": 1, **values}:
        return previous
    return settings_text(values)


def configuration_diffs(
    previous: dict[str, str | None],
    changes: dict[str, str],
    scripts: Path,
) -> dict[str, str]:
    diffs = {}
    for name, new in changes.items():
        old = previous[name] or ""
        filename = Path(name).name
        if filename == "hooks.json":
            old, new = visible_hooks(old, scripts), visible_hooks(new, scripts)
        elif filename == "AGENTS.md":
            old, new = visible_instructions(old), visible_instructions(new)
        diffs[name] = "".join(
            unified_diff(
                old.splitlines(True),
                new.splitlines(True),
                fromfile=name,
                tofile=name,
            )
        )
    return diffs
