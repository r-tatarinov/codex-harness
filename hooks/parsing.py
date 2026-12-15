from codex_harness.hooks.validation import HookInput

from ..checks.analyzers.schema import ToolFinding
from .schema import AttemptState, HookResult, HookStatus, OperationRecord


class RequestBaseline:
    INPUT = HookInput

    def __init__(self, policy: str) -> None:
        self.policy = policy

    def request_findings(self, state: dict, maximum: int) -> list[ToolFinding]:
        self.validate_request_policy(state)
        if (
            state.get("status") != "prepared"
            or not isinstance(state.get("findings"), list)
            or type(state.get("continuations")) is not int
            or (not 0 <= state["continuations"] <= maximum)
        ):
            raise ValueError("Invalid request baseline")
        self.INPUT.validate_fingerprint(state.get("last_failed_input"), "request input")
        return [ToolFinding(**item) for item in state["findings"]]

    def validate_request_policy(self, state: dict) -> None:
        if type(state.get("schema_version")) is not int or state["schema_version"] != 1:
            raise ValueError("Invalid request baseline version")
        if state.get("policy") != self.policy:
            raise ValueError(
                "Request baseline policy changed; start a new Codex request"
            )

    def capture_input(self, state: dict) -> str:
        self.validate_request_policy(state)
        value = state.get("input")
        if (
            state.get("status") not in ("processing", "unavailable")
            or value is None
            or "findings" in state
            or (type(state.get("continuations")) is not int)
            or (state["continuations"] != 0)
        ):
            raise ValueError(
                "Interrupted request has no verifiable original input; start a new Codex request"
            )
        self.INPUT.validate_fingerprint(value, "capture input")
        return value


class OperationDocument:
    INPUT = HookInput

    def parse_operation(self, raw: object, scope: str) -> OperationRecord:
        if not isinstance(raw, dict) or raw.get("scope") != scope:
            raise ValueError("Invalid operation scope")
        request = self.INPUT.identifier(raw.get("request"), "operation request")
        policy = self.INPUT.identifier(raw.get("policy"), "operation policy")
        result = self.parse_result(raw.get("result"))
        completed = raw.get("completed")
        files = raw.get("files")
        if type(completed) is not bool or not isinstance(files, dict):
            raise ValueError("Invalid operation completion or file fingerprints")
        if not completed and result.status in (
            HookStatus.PASS,
            HookStatus.CHECK_FAILED,
        ):
            raise ValueError("Verification outcome has no completion marker")
        if result.status == HookStatus.PASS and (not files):
            raise ValueError("PASS has no verified file coverage")
        if completed and result.status == HookStatus.PREPARED:
            raise ValueError("Preparation is not a completed verification")
        for name, fingerprint in files.items():
            self.INPUT.identifier(name, "operation file")
            self.INPUT.validate_fingerprint(fingerprint, "operation file")
        return OperationRecord(scope, request, policy, result, completed, files)

    def parse_result(self, raw: object) -> HookResult:
        if not isinstance(raw, dict):
            raise TypeError("Invalid operation result")
        status = HookStatus(
            self.INPUT.identifier(raw.get("status"), "operation status")
        )
        reason = self.INPUT.identifier(raw.get("reason"), "operation reason")
        return HookResult(status, reason)


class RetryDocument:
    INPUT = HookInput

    def __init__(self, scope: str) -> None:
        self.scope = scope
        self.operations = OperationDocument()

    def parse_attempts(self, raw: object) -> AttemptState:
        if not isinstance(raw, dict):
            raise TypeError("Invalid retry state: expected an object")
        version = raw.get("schema_version", 1)
        if type(version) is not int or version not in (1, 2):
            raise ValueError("Unsupported retry state version")
        count = raw.get("consecutive_failed_attempts")
        if type(count) is not int or count < 0:
            raise ValueError("Invalid retry state: consecutive_failed_attempts")
        failure = raw["last_failure"]
        if count > 0:
            self.INPUT.identifier(failure, "retry state last_failure")
        elif failure is not None and (not isinstance(failure, str)):
            raise ValueError("Invalid retry state: last_failure")
        operations = raw.get("operations", {})
        if not isinstance(operations, dict):
            raise TypeError("Invalid operation records")
        return AttemptState(
            count,
            failure,
            {
                self.INPUT.identifier(
                    key, "operation id"
                ): self.operations.parse_operation(value, self.scope)
                for key, value in operations.items()
            },
        )
