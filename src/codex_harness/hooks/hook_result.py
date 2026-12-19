from dataclasses import dataclass

from codex_harness.hooks.hook_status import HookStatus


@dataclass(frozen=True)
class HookResult:
    status: HookStatus
    reason: str
    continue_agent: bool = False

    @property
    def blocked(self) -> bool:
        return self.status in (HookStatus.CHECK_FAILED, HookStatus.HARNESS_ERROR)
