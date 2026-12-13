import json
import os
import re
import shlex
import tomllib
from collections.abc import Iterator
from pathlib import Path

from .schema import Report


def format_report(report: Report) -> str:
    lines = ["Codex Harness Doctor", ""]
    lines.extend(
        f"{item.name:<16} {item.status:<7} {item.detail}" for item in report.checks
    )
    lines.extend(("", f"Result: {report.status}"))
    return "\n".join(lines)


def protocol_result(output: str, event: str) -> tuple[str, bool]:
    raw = json.loads(output)
    if not isinstance(raw, dict):
        raise TypeError("Hook output is not an object")
    specific = raw.get("hookSpecificOutput", {})
    if not isinstance(specific, dict) or specific.get("hookEventName") != event:
        raise ValueError("Incorrect hook response event")
    forbidden = {"suppressOutput", "updatedMCPToolOutput"}
    if event == "PreToolUse":
        forbidden.update(("continue", "stopReason"))
    if forbidden.intersection(raw):
        raise ValueError("Unsupported hook response fields")
    context = specific.get("additionalContext", "")
    if not isinstance(context, str) or ": " not in context:
        raise ValueError("No explicit Harness execution result")
    status = context.split(": ", 1)[0]
    blocked = (
        specific.get("permissionDecision") == "deny"
        if event == "PreToolUse"
        else raw.get("decision") == "block"
    )
    return status, blocked


def command_tokens(value: object) -> list[str]:
    if not isinstance(value, str):
        raise TypeError("Hook command must be a string")
    tokens = shlex.split(value, posix=os.name != "nt")
    return [token.strip('"') for token in tokens] if os.name == "nt" else tokens


def effective_command(handler: dict) -> object:
    if os.name == "nt":
        return handler.get(
            "commandWindows", handler.get("command_windows", handler.get("command"))
        )
    return handler.get("command")


def event_key(event: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", event).lower()


def harness_handler(handler: dict) -> bool:
    return any(
        isinstance(handler.get(field), str) and token in handler[field]
        for field in ("command", "commandWindows", "command_windows")
        for token in (
            "codex-harness",
            "codex_harness",
            "hooks/pre_tool.py",
            "hooks/post_tool.py",
        )
    )


def handler_errors(group: dict, handler: dict, event: str = "PreToolUse") -> list[str]:
    errors = []
    allowed = {
        "type",
        "command",
        "commandWindows",
        "command_windows",
        "timeout",
        "statusMessage",
        "async",
        "additionalContextLimit",
    }
    if set(handler) - allowed:
        errors.append("Unsupported Harness handler fields")
    if handler.get("type") != "command":
        errors.append("Harness requires a command handler")
    if handler.get("async", False) is not False:
        errors.append("Mandatory Harness gates must not run asynchronously")
    timeout = handler.get("timeout", 600)
    if type(timeout) not in (int, float) or timeout <= 0:
        errors.append("Hook timeout must be positive")
    errors.extend(_matcher_errors(group.get("matcher", "*"), event))
    return errors


def _matcher_errors(matcher: object, event: str) -> list[str]:
    errors = []
    if event in {"UserPromptSubmit", "Stop"} and matcher not in ("", "*"):
        errors.append("Request gates must not restrict events with a matcher")
    if not isinstance(matcher, str):
        errors.append("Hook matcher must be a string")
        return errors
    try:
        matches = matcher in ("", "*") or re.search(matcher, "apply_patch") is not None
    except re.error:
        matches = False
    if not matches:
        errors.append("Matcher does not cover apply_patch; use ^apply_patch$")
    return errors


def parse_hook_source(path: Path, text: str) -> dict:
    raw = json.loads(text) if path.suffix == ".json" else tomllib.loads(text)
    if not isinstance(raw, dict) or not isinstance(raw.get("hooks", {}), dict):
        raise TypeError("Invalid hook configuration object")
    if not isinstance(raw.get("features", {}), dict):
        raise TypeError("Invalid features configuration")
    states = raw.setdefault("hooks", {}).get("state", {})
    if not isinstance(states, dict) or any(
        not isinstance(state, dict) for state in states.values()
    ):
        raise TypeError("Invalid hook state")
    return raw


def existing_handlers(
    sources: dict[Path, dict], event: str
) -> tuple[list[tuple[Path, dict, dict]], list[str]]:
    result = []
    errors = []
    for path, raw in sources.items():
        if raw.get("features", {}).get("hooks") is False:
            errors.append(f"Hooks disabled in {path}")
        for position, group, handler in harness_handlers(raw["hooks"], event):
            errors.extend(handler_errors(group, handler, event))
            if handler_disabled(sources, path, event, position):
                errors.append("Harness handler is disabled")
            result.append((path, group, handler))
    return result, errors


def handler_disabled(
    sources: dict[Path, dict], path: Path, event: str, position: str
) -> bool:
    key = f"{path}:{event_key(event)}:{position}"
    return any(
        source["hooks"].get("state", {}).get(key, {}).get("enabled") is False
        for source in sources.values()
    )


def harness_handlers(hooks: dict, event: str) -> Iterator[tuple[str, dict, dict]]:
    groups = hooks.get(event, [])
    if not isinstance(groups, list):
        raise TypeError(f"{event} must be an array")
    for index, group in enumerate(groups):
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            raise TypeError(f"Invalid {event} group")
        for number, handler in enumerate(group["hooks"]):
            if not isinstance(handler, dict):
                raise TypeError("Invalid hook handler")
            if harness_handler(handler):
                yield f"{index}:{number}", group, handler


def source_paths(cwd: Path | None, codex_home: Path) -> tuple[Path, ...]:
    directories = [Path("/etc/codex"), codex_home]
    if cwd is not None:
        directories.extend(
            parent / ".codex" for parent in reversed((cwd, *cwd.parents))
        )
    return tuple(
        dict.fromkeys(
            directory / name
            for directory in directories
            for name in ("config.toml", "hooks.json")
        )
    )
