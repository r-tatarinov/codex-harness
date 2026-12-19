from dataclasses import replace

from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.hooks.hook_input import HookInput
from codex_harness.hooks.hook_result import HookResult
from codex_harness.hooks.hook_status import HookStatus
from codex_harness.hooks.retries.attempt_state import AttemptState
from codex_harness.hooks.retries.retry_scope import RetryScope

from .operation_record import OperationRecord


class OperationStore:
    INPUT = HookInput

    def __init__(self, scope: RetryScope, event: dict, settings: QualityConfig) -> None:
        self._scope = scope
        self._key = self.INPUT.digest(event["tool_use_id"])
        self._request = self.INPUT.digest(event["tool_input"]["command"])
        self._policy = self.INPUT.policy_digest(settings)
        self.snapshot_path = scope.path / f"patch-{self._key}.json"

    def get(self, state: AttemptState) -> OperationRecord | None:
        record = state.operations.get(self._key)
        if record is not None and (
            record.request != self._request or record.policy != self._policy
        ):
            raise ValueError("Operation input or verification policy has changed")
        return record

    def replay_preparation(
        self, record: OperationRecord, files: dict[str, str | None]
    ) -> HookResult:
        if record.completed or record.result.blocked:
            raise ValueError("Operation identifier has already been used")
        if record.result.status == HookStatus.PREPARED and (
            not self.snapshot_path.is_file()
        ):
            raise ValueError("Prepared operation has no baseline")
        return record.confirmed_result(files)

    def replay_verification(
        self, record: OperationRecord, files: dict[str, str | None]
    ) -> HookResult | None:
        if record.result.status == HookStatus.HARNESS_ERROR:
            return record.result
        if record.completed:
            return record.confirmed_result(files)
        if record.files.keys() != files.keys():
            raise ValueError("Baseline file coverage does not match the operation")
        return None

    def save(
        self,
        state: AttemptState,
        result: HookResult,
        files: dict[str, str | None],
        *,
        completed: bool,
    ) -> HookResult:
        record = OperationRecord(
            self._scope.path.name, self._request, self._policy, result, completed, files
        )
        updated = {**state.operations, self._key: record}
        self._scope.save(replace(state, operations=updated))
        return result
