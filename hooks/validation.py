import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from ..checks.config.schema import QualityConfig
from ..checks.snapshots.schema import Snapshot


def identifier(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError(f"Missing or invalid {name}; cannot determine retry scope")
    return value


def validate_event(value: object, event_name: str) -> dict | None:
    if not isinstance(value, dict):
        raise TypeError("Hook input must be a JSON object")
    if value.get("hook_event_name") != event_name:
        raise ValueError("hook_event_name does not match the entry point")
    if event_name in {"PreToolUse", "PostToolUse"}:
        if identifier(value.get("tool_name"), "tool_name") != "apply_patch":
            return None
        identifier(value.get("tool_use_id"), "tool_use_id")
        tool_input = value.get("tool_input")
        if not isinstance(tool_input, dict):
            raise TypeError("tool_input must be an object")
        identifier(tool_input.get("command"), "tool_input.command")
    cwd = identifier(value.get("cwd"), "cwd")
    return {**value, "cwd": Path(cwd).resolve()}


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def policy_digest(settings: QualityConfig) -> str:
    return digest(json.dumps(asdict(settings), sort_keys=True))


def fingerprints(snapshot: Snapshot) -> dict[str, str | None]:
    result = {}
    for name, value in snapshot.files.items():
        content = value["content"]
        result[name] = digest(content) if content is not None else None
    return result


def checked_paths(
    event: dict, applicable: Callable[[Path], bool], root: Path | None = None
) -> list[Path]:
    command = event["tool_input"]["command"]
    lines = command.strip().splitlines()
    if lines[0] != "*** Begin Patch" or lines[-1] != "*** End Patch":
        raise ValueError("Cannot determine files from malformed apply_patch input")
    names = re.findall(
        r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$",
        command,
        re.MULTILINE,
    )
    paths = dict.fromkeys((event["cwd"] / name.strip()).resolve() for name in names)
    if root is not None and any(not path.is_relative_to(root) for path in paths):
        raise ValueError("Patch escapes the selected project root")
    return [path for path in paths if applicable(path)]
