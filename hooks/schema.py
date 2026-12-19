from dataclasses import dataclass, field
from enum import StrEnum


class HookStatus(StrEnum):
    PREPARED = "PREPARED"
    PASS = "PASS"
    CHECK_FAILED = "CHECK_FAILED"
    CHECK_UNAVAILABLE = "CHECK_UNAVAILABLE"
    HARNESS_ERROR = "HARNESS_ERROR"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class GuidanceCursor:
    device: int
    inode: int
    offset: int
    anchor: str
    present: bool

    @classmethod
    def parse(cls, raw: object) -> "GuidanceCursor":
        if not isinstance(raw, dict):
            raise TypeError("Invalid guidance cursor")
        for key in ("device", "inode", "offset"):
            if type(raw.get(key)) is not int or raw[key] < 0:
                raise ValueError("Invalid guidance cursor position")
        if (
            not isinstance(raw.get("anchor"), str)
            or type(raw.get("present")) is not bool
        ):
            raise ValueError("Invalid guidance cursor content")
        return cls(
            raw["device"], raw["inode"], raw["offset"], raw["anchor"], raw["present"]
        )


@dataclass(frozen=True)
class HookResult:
    status: HookStatus
    reason: str
    continue_agent: bool = False

    @property
    def blocked(self) -> bool:
        return self.status in (HookStatus.CHECK_FAILED, HookStatus.HARNESS_ERROR)


@dataclass(frozen=True)
class OperationRecord:
    scope: str
    request: str
    policy: str
    result: HookResult
    completed: bool
    files: dict[str, str | None]

    def confirmed_result(self, files: dict[str, str | None]) -> HookResult:
        if self.files != files:
            raise ValueError("Recorded operation does not match current files")
        return self.result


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
