from codex_harness.checks.analyzers.tool_finding import ToolFinding

from .hook_input import HookInput
from .hook_result import HookResult
from .hook_status import HookStatus


class RequestBaseline:
    INPUT = HookInput

    def __init__(self, policy: str) -> None:
        self.policy = policy

    def matches_policy(self, state: dict) -> bool:
        if type(state.get("schema_version")) is not int or state["schema_version"] != 1:
            raise ValueError("Invalid request baseline version")
        stored = state.get("policy")
        if stored == self.policy:
            return True
        if stored is None:
            raise ValueError("Missing request baseline policy")
        self.INPUT.validate_fingerprint(stored, "request policy")
        return False

    def request_findings(self, state: dict, maximum: int) -> list[ToolFinding]:
        if (
            state.get("status") != "prepared"
            or not isinstance(state.get("findings"), list)
            or type(state.get("continuations")) is not int
            or (not 0 <= state["continuations"] <= maximum)
        ):
            raise ValueError("Invalid request baseline")
        self.INPUT.validate_fingerprint(state.get("last_failed_input"), "request input")
        return [ToolFinding(**item) for item in state["findings"]]

    def unavailable_result(self, state: dict) -> HookResult:
        self.validate_capture(state)
        return HookResult(
            HookStatus.CHECK_UNAVAILABLE,
            self.INPUT.identifier(state.get("reason"), "analyzer failure"),
        )

    def validate_capture(self, state: dict) -> None:
        value = state.get("input")
        if (
            state.get("status") not in ("processing", "unavailable")
            or (value is None and ("input" in state or "analyzer" in state))
            or "last_failed_input" in state
            or "findings" in state
            or (type(state.get("continuations")) is not int)
            or (state["continuations"] != 0)
        ):
            raise ValueError(
                "Interrupted request has no verifiable original input; start a new Codex request"
            )
        self.INPUT.validate_fingerprint(value, "capture input")
