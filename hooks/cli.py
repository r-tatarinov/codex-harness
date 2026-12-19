import importlib
import json
import sys

from .response import HookResponse


def pre_tool() -> int:
    return _run("PreToolUse", ("UserPromptSubmit", "SessionStart"))


def post_tool() -> int:
    return _run("PostToolUse", ("Stop",))


def _run(tool_event: str, request_events: tuple[str, ...]) -> int:
    runner = None
    event_name = tool_event
    try:
        event = json.load(sys.stdin)
        if isinstance(event, dict) and event.get("hook_event_name") in request_events:
            event_name = event["hook_event_name"]
        runtime = importlib.import_module("codex_harness.hooks.runtime")
        runner = runtime.HookRuntime()
        result = runner.execute(event, event_name)
        output = json.dumps(HookResponse(event_name).render(result, runner.context))
    except (Exception, SystemExit) as exc:
        reason = f"HARNESS_ERROR: Verification infrastructure failure ({type(exc).__name__}): {exc}"
        if runner is not None and event_name == tool_event:
            try:
                runner.record_error(event, event_name)
            except (Exception, SystemExit):
                reason += "; execution record unavailable (UNKNOWN)"
        output = json.dumps(HookResponse(event_name).blocked(reason))
    return _deliver(output)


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
