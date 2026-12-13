import json
import os
import shlex
import subprocess
from pathlib import Path

from .doctor.parsing import command_tokens, effective_command, existing_handlers
from .installation_schema import EVENTS, HookStatus


def hook_command(scripts: Path, event: str) -> str:
    stage = "pre" if event in {"PreToolUse", "UserPromptSubmit"} else "post"
    suffix = ".exe" if os.name == "nt" else ""
    command = str(scripts / f"codex-harness-{stage}-tool{suffix}")
    return (
        subprocess.list2cmdline([command]) if os.name == "nt" else shlex.quote(command)
    )


def hook_group(event: str, command: str, timeout: float) -> dict:
    group: dict = {
        "hooks": [{"type": "command", "command": command, "timeout": timeout}]
    }
    if "ToolUse" in event:
        group["matcher"] = "^apply_patch$"
    return group


def registered_command(handler: dict, expected: str) -> str | None:
    raw = effective_command(handler)
    if not isinstance(raw, str):
        return None
    try:
        actual = command_tokens(raw)
    except ValueError:
        return None
    return raw if actual == command_tokens(expected) else None


def hook_status(
    sources: dict[Path, dict],
    scripts: Path,
    minimum: int,
    event: str,
    target: Path,
) -> HookStatus:
    command = hook_command(scripts, event)
    found, errors = existing_handlers(sources, event)
    if not found:
        return HookStatus(event, command, minimum, conflicts=tuple(errors))
    if len(found) > 1:
        errors.append(f"Duplicate {event} Harness hooks; resolve them before init")
    source, group, handler = found[0]
    local = source == target
    actual = registered_command(handler, command)
    if actual is None:
        errors.append(
            f"Existing {event} uses another Harness installation; update it explicitly"
        )
    timeout = handler.get("timeout", 600)
    if type(timeout) not in (int, float):
        timeout = None
    too_short = timeout is not None and timeout < minimum
    repairable = too_short and local and not errors and len(group["hooks"]) == 1
    if too_short and not repairable:
        errors.append(
            f"Existing {event} timeout in {source} must be at least {minimum} seconds"
        )
    return HookStatus(
        event,
        command,
        minimum,
        actual,
        timeout,
        registered=True,
        local=local,
        conflicts=tuple(errors),
        repairable=repairable,
        sources=tuple(dict.fromkeys(str(path) for path, _, _ in found)),
    )


def visible_hooks(text: str, scripts: Path) -> str:
    if not text:
        return ""
    hooks = json.loads(text).get("hooks", {})
    visible = {}
    for event in EVENTS:
        expected = hook_command(scripts, event)
        for group in hooks.get(event, []):
            handlers = group["hooks"]
            if len(handlers) != 1:
                continue
            handler = handlers[0]
            if registered_command(handler, expected):
                visible[event] = [
                    hook_group(event, expected, handler.get("timeout", 600))
                ]
    return json.dumps({"hooks": visible}, indent=2) + "\n"
