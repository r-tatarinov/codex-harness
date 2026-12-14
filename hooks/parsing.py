from ..checks.analyzers.schema import ToolFinding
from .schema import AttemptState, HookResult, HookStatus, OperationRecord
from .validation import identifier


def request_findings(state: dict, policy: str, maximum: int) -> list[ToolFinding]:
    validate_request_policy(state, policy)
    if state.get("status") != "prepared":
        analyzer = state.get("analyzer", "file discovery")
        raise ValueError(
            f"Request baseline capture was interrupted during {analyzer}; no complete baseline exists. Start a new Codex request."
        )
    if (
        not isinstance(state.get("findings"), list)
        or type(state.get("continuations")) is not int
        or not 0 <= state["continuations"] <= maximum
    ):
        raise ValueError("Invalid request baseline")
    validate_fingerprint(state.get("last_failed_input"), "request input")
    return [ToolFinding(**item) for item in state["findings"]]


def validate_request_policy(state: dict, policy: str) -> None:
    if type(state.get("schema_version")) is not int or state["schema_version"] != 1:
        raise ValueError("Invalid request baseline version")
    if state.get("policy") != policy:
        raise ValueError("Request baseline policy changed; start a new Codex request")


def capture_input(state: dict, policy: str) -> str:
    validate_request_policy(state, policy)
    value = state.get("input")
    if (
        state.get("status") != "processing"
        or value is None
        or "findings" in state
        or type(state.get("continuations")) is not int
        or state["continuations"] != 0
    ):
        raise ValueError(
            "Interrupted request has no verifiable original input; start a new Codex request"
        )
    validate_fingerprint(value, "capture input")
    return value


def parse_operation(raw: object, scope: str) -> OperationRecord:
    if not isinstance(raw, dict) or raw.get("scope") != scope:
        raise ValueError("Invalid operation scope")
    request = identifier(raw.get("request"), "operation request")
    policy = identifier(raw.get("policy"), "operation policy")
    result = parse_result(raw.get("result"))
    completed = raw.get("completed")
    files = raw.get("files")
    if type(completed) is not bool or not isinstance(files, dict):
        raise ValueError("Invalid operation completion or file fingerprints")
    if not completed and result.status in (HookStatus.PASS, HookStatus.CHECK_FAILED):
        raise ValueError("Verification outcome has no completion marker")
    if result.status == HookStatus.PASS and not files:
        raise ValueError("PASS has no verified file coverage")
    if completed and result.status == HookStatus.PREPARED:
        raise ValueError("Preparation is not a completed verification")
    for name, fingerprint in files.items():
        identifier(name, "operation file")
        validate_fingerprint(fingerprint, "operation file")
    return OperationRecord(scope, request, policy, result, completed, files)


def parse_result(raw: object) -> HookResult:
    if not isinstance(raw, dict):
        raise TypeError("Invalid operation result")
    status = HookStatus(identifier(raw.get("status"), "operation status"))
    reason = identifier(raw.get("reason"), "operation reason")
    return HookResult(status, reason)


def validate_fingerprint(value: object, source: str) -> None:
    if value is None:
        return
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise ValueError(f"Invalid {source} fingerprint")


def parse_attempts(raw: object, scope: str) -> AttemptState:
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
        identifier(failure, "retry state last_failure")
    elif failure is not None and not isinstance(failure, str):
        raise ValueError("Invalid retry state: last_failure")
    operations = raw.get("operations", {})
    if not isinstance(operations, dict):
        raise TypeError("Invalid operation records")
    return AttemptState(
        count,
        failure,
        {
            identifier(key, "operation id"): parse_operation(value, scope)
            for key, value in operations.items()
        },
    )
