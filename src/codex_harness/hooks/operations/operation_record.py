from dataclasses import dataclass

from codex_harness.hooks.hook_result import HookResult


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
