from dataclasses import dataclass


@dataclass(frozen=True)
class HookRegistrationStatus:
    event: str
    expected_command: str
    expected_timeout: int
    command: str | None = None
    timeout: float | None = None
    registered: bool = False
    local: bool = False
    conflicts: tuple[str, ...] = ()
    repairable: bool = False
    sources: tuple[str, ...] = ()
