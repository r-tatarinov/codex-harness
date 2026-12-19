from codex_harness.hooks.hook_input import HookInput
from codex_harness.hooks.operations.operation_document import OperationDocument

from .attempt_state import AttemptState


class RetryDocument:
    OPERATION_DOCUMENT = OperationDocument
    INPUT = HookInput

    def __init__(self, scope: str) -> None:
        self.scope = scope
        self.operations = self.OPERATION_DOCUMENT()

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
