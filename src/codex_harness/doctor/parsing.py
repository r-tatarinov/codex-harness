import json
import os
import re
import shlex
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
    matcher = group.get("matcher", "*")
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


def hook_tables(raw: object) -> dict:
    if not isinstance(raw, dict) or not isinstance(raw.get("hooks", {}), dict):
        raise TypeError("Invalid hook configuration object")
    return raw.get("hooks", {})


def existing_handlers(sources: dict, event: str) -> list[dict]:
    result = []
    for path, raw in sources.items():
        if raw.get("features", {}).get("hooks") is False:
            raise ValueError(f"Hooks disabled in {path}")
        for index, group in enumerate(hook_tables(raw).get(event, [])):
            for number, handler in enumerate(group.get("hooks", [])):
                if not harness_handler(handler):
                    continue
                errors = handler_errors(group, handler, event)
                key = f"{path}:{event_key(event)}:{index}:{number}"
                if any(
                    hook_tables(value).get("state", {}).get(key, {}).get("enabled")
                    is False
                    for value in sources.values()
                ):
                    errors.append("Harness handler is disabled")
                if errors:
                    raise ValueError(f"{event}: {'; '.join(errors)}")
                result.append(handler)
    return result


def source_paths(cwd: Path, codex_home: Path) -> tuple[Path, ...]:
    directories = [Path("/etc/codex"), codex_home]
    directories.extend(parent / ".codex" for parent in reversed((cwd, *cwd.parents)))
    return tuple(
        dict.fromkeys(
            directory / name
            for directory in directories
            for name in ("config.toml", "hooks.json")
        )
    )
