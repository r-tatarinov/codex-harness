import json

from .schema import HookResult, HookStatus


class HookResponse:
    def __init__(self, event: str) -> None:
        self.event = event

    def render(self, result: HookResult, guidance: str = "") -> dict:
        reason = f"{result.status}: {result.reason}"
        if result.blocked:
            return self.blocked(reason, result.continue_agent)
        if self.event == "Stop":
            return {"systemMessage": reason}
        if guidance:
            return {
                "systemMessage": reason,
                "hookSpecificOutput": {
                    "hookEventName": self.event,
                    "additionalContext": guidance,
                },
            }
        if result.status != HookStatus.CHECK_UNAVAILABLE:
            return {
                "systemMessage": reason,
                "hookSpecificOutput": {"hookEventName": self.event},
            }
        return {
            "hookSpecificOutput": {
                "hookEventName": self.event,
                "additionalContext": reason,
            }
        }

    def blocked(self, reason: str, continue_agent: bool = False) -> dict:
        if self.event == "UserPromptSubmit" or (
            self.event == "Stop" and continue_agent
        ):
            return {"decision": "block", "reason": reason}
        if self.event in {"Stop", "SessionStart"}:
            return {"continue": False, "stopReason": reason, "systemMessage": reason}
        if self.event == "PostToolUse":
            return {
                "decision": "block",
                "reason": reason,
                "hookSpecificOutput": {
                    "hookEventName": self.event,
                },
            }
        return {
            "hookSpecificOutput": {
                "hookEventName": self.event,
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }

    def protocol_result(self, output: str) -> tuple[str, bool]:
        raw = json.loads(output)
        if not isinstance(raw, dict):
            raise TypeError("Hook output is not an object")
        specific = raw.get("hookSpecificOutput", {})
        if (
            not isinstance(specific, dict)
            or specific.get(
                "hookEventName",
                (
                    self.event
                    if self.event in {"Stop", "UserPromptSubmit", "SessionStart"}
                    else None
                ),
            )
            != self.event
        ):
            raise ValueError("Incorrect hook response event")
        forbidden = {"suppressOutput", "updatedMCPToolOutput"}
        if self.event == "PreToolUse":
            forbidden.update(("continue", "stopReason"))
        if forbidden.intersection(raw):
            raise ValueError("Unsupported hook response fields")
        context = (
            raw.get("systemMessage")
            or raw.get("reason")
            or specific.get("permissionDecisionReason")
            or specific.get("additionalContext", "")
        )
        if not isinstance(context, str) or ": " not in context:
            raise ValueError("No explicit Harness execution result")
        status = context.split(": ", 1)[0]
        blocked = (
            specific.get("permissionDecision") == "deny"
            or raw.get("decision") == "block"
            or raw.get("continue") is False
        )
        return (status, blocked)
