from dataclasses import replace
from pathlib import Path

from codex_harness.checks.analyzers.analyzer_execution_error import (
    AnalyzerExecutionError,
)
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.snapshots import SnapshotChecker, SnapshotStore
from codex_harness.checks.snapshots.snapshot import Snapshot
from codex_harness.hooks.hook_input import HookInput
from codex_harness.hooks.hook_result import HookResult
from codex_harness.hooks.hook_status import HookStatus
from codex_harness.hooks.regression_report import RegressionReport
from codex_harness.hooks.retries.attempt_state import AttemptState
from codex_harness.hooks.retries.retry_scope import RetryScope
from codex_harness.hooks.retries.retry_store import RetryStore

from .operation_store import OperationStore


class PostToolHook:
    REGRESSION_REPORT = RegressionReport
    INPUT = HookInput
    OPERATIONS = OperationStore

    def __init__(
        self,
        settings: QualityConfig,
        retries: RetryStore,
        snapshots: SnapshotStore,
        checker: SnapshotChecker,
    ) -> None:
        self._settings = settings
        self._report = self.REGRESSION_REPORT()
        self._retries = retries
        self._snapshots = snapshots
        self._checker = checker

    def process_patch(self, event: dict) -> HookResult:
        scope = self._retries.scope(event)
        operations = self.OPERATIONS(scope, event, self._settings)
        with scope.locked():
            state = scope.load()
            previous = operations.get(state)
            if previous is None:
                raise ValueError("UNKNOWN: no confirmed PreToolUse for this operation")
            project = self._settings.project
            paths = self.INPUT.checked_paths(
                event, self._checker.applicable, project.path if project else None
            )
            current = self._snapshots.capture(paths, event["cwd"], event["tool_use_id"])
            files = self.INPUT.fingerprints(current)
            replay = operations.replay_verification(previous, files)
            if replay is not None:
                return replay
            result = previous.result
            if result.status == HookStatus.PREPARED:
                state, result = self._verify(
                    current, state, operations.snapshot_path, previous.files, scope
                )
                self._snapshots.verify_unchanged(current, "verification")
            return operations.save(state, result, files, completed=True)

    def _verify(
        self,
        current: Snapshot,
        state: AttemptState,
        path: Path,
        baseline: dict[str, str | None],
        scope: RetryScope,
    ) -> tuple[AttemptState, HookResult]:
        maximum = self._settings.max_attempts
        with self._snapshots.consume(path) as snapshot:
            if self.INPUT.fingerprints(snapshot) != baseline:
                raise ValueError("Snapshot content differs from confirmed baseline")
            if state.consecutive_failed_attempts >= maximum:
                return (
                    state,
                    HookResult(HookStatus.CHECK_FAILED, state.failure_reason(maximum)),
                )
            warnings: list[str] = []
            after: list[ToolFinding] = []
            try:
                regressions = self._checker.check(
                    snapshot,
                    current,
                    on_unavailable=warnings.append,
                    on_findings=after.extend if scope.reporting else None,
                )
            except AnalyzerExecutionError as exc:
                return (state, HookResult(HookStatus.CHECK_UNAVAILABLE, str(exc)))
            if regressions is None:
                return (
                    state,
                    HookResult(
                        HookStatus.NOT_APPLICABLE, "No checked file content changed"
                    ),
                )
        scope.report(after, regressions, incomplete=bool(warnings))
        return self._outcome(state, regressions, warnings)

    def _outcome(
        self, state: AttemptState, regressions: list[ToolFinding], warnings: list[str]
    ) -> tuple[AttemptState, HookResult]:
        if warnings and (not regressions):
            return (
                state,
                HookResult(HookStatus.CHECK_UNAVAILABLE, "\n".join(warnings)),
            )
        if not regressions:
            return (
                replace(state, consecutive_failed_attempts=0, last_failure=None),
                HookResult(
                    HookStatus.PASS,
                    "Before/after comparison completed without regressions",
                ),
            )
        updated = replace(
            state,
            consecutive_failed_attempts=state.consecutive_failed_attempts + 1,
            last_failure=self._report.render(regressions, warnings),
        )
        return (
            updated,
            HookResult(
                HookStatus.CHECK_FAILED,
                updated.failure_reason(self._settings.max_attempts),
            ),
        )
