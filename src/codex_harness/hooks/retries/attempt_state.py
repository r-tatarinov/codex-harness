from dataclasses import dataclass, field

from codex_harness.hooks.operations.operation_record import OperationRecord


@dataclass(frozen=True)
class AttemptState:
    consecutive_failed_attempts: int = 0
    last_failure: str | None = None
    operations: dict[str, OperationRecord] = field(default_factory=dict)

    def failure_reason(self, maximum: int) -> str:
        count = min(self.consecutive_failed_attempts, maximum)
        lines = ["Verification failed.", f"Verification attempt {count}/{maximum}"]
        if count >= maximum:
            lines.append("Retry limit reached for the current turn.")
        lines.extend(("", "Last diagnostics:", self.last_failure or ""))
        return "\n".join(lines)
