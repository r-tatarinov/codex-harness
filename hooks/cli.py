import importlib
import json
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .schema import HookResult


def pre_tool() -> int:
    return _run("PreToolUse", "UserPromptSubmit")


def post_tool() -> int:
    return _run("PostToolUse", "Stop")


def _run(tool_event: str, request_event: str) -> int:
    runner = None
    event_name = tool_event
    try:
        event = json.load(sys.stdin)
        if isinstance(event, dict) and event.get("hook_event_name") == request_event:
            event_name = request_event
        runtime = importlib.import_module("codex_harness.hooks.runtime")
        runner = runtime.HookRuntime()
        result = runner.execute(event, event_name)
        output = json.dumps(_response(event_name, result))
    except (Exception, SystemExit) as exc:
        reason = f"HARNESS_ERROR: Verification infrastructure failure ({type(exc).__name__}): {exc}"
        if runner is not None and event_name == tool_event:
            try:
                runner.record_error(event, event_name)
            except (Exception, SystemExit):
                reason += "; execution record unavailable (UNKNOWN)"
        output = json.dumps(_blocked(event_name, reason))
    return _deliver(output)


def _response(event_name: str, result: "HookResult") -> dict:
    reason = f"{result.status}: {result.reason}"
    if result.blocked:
        return _blocked(event_name, reason, result.continue_agent)
    if event_name == "UserPromptSubmit" and result.status == "PREPARED":
        startup = importlib.import_module("codex_harness.startup_cli")
        warning = startup.activate_existing_panel()
        if warning:
            reason += "\n" + warning
        defaults = importlib.import_module("codex_harness.checks.config.defaults")
        guidance = defaults.ENGINEERING_GUIDELINES.read_text("utf-8").strip()
        return {
            "systemMessage": reason,
            "hookSpecificOutput": {
                "hookEventName": event_name,
                "additionalContext": guidance,
            },
        }
    if event_name in {"Stop", "UserPromptSubmit"}:
        return {"systemMessage": reason}
    return {
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "additionalContext": reason,
        }
    }


def _blocked(event_name: str, reason: str, continue_agent: bool = False) -> dict:
    if event_name == "UserPromptSubmit" or (event_name == "Stop" and continue_agent):
        return {"decision": "block", "reason": reason}
    if event_name == "Stop":
        return {"continue": False, "stopReason": reason, "systemMessage": reason}
    if event_name == "PostToolUse":
        return {
            "decision": "block",
            "reason": reason,
            "hookSpecificOutput": {
                "hookEventName": event_name,
                "additionalContext": reason,
            },
        }
    return {
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
            "additionalContext": reason,
        }
    }


def _deliver(output: str) -> int:
    try:
        print(output, flush=True)
        return 0
    except (OSError, ValueError):
        sys.stdout = None
    try:
        print(
            "HARNESS_ERROR: Unable to deliver hook response",
            file=sys.stderr,
            flush=True,
        )
    except (OSError, ValueError):
        sys.stderr = None
    return 2
