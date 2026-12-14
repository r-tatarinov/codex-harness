from dataclasses import replace
from pathlib import Path

from ..checks.analyzers.errors import AnalyzerExecutionError
from ..checks.analyzers.schema import ToolFinding
from ..checks.config.schema import QualityConfig
from ..checks.snapshots import SnapshotChecker, SnapshotStore
from ..checks.snapshots.schema import Snapshot
from .operations import OperationStore
from .presentation import build_reason, failure_reason
from .retry_state import RetryStore
from .schema import AttemptState, HookResult, HookStatus
from .validation import checked_paths, fingerprints


class PostToolHook:
    def __init__(
        self,
        settings: QualityConfig,
        retries: RetryStore,
        snapshots: SnapshotStore,
        checker: SnapshotChecker,
    ) -> None:
        self._settings = settings
        self._retries = retries
        self._snapshots = snapshots
        self._checker = checker

    def process_patch(self, event: dict) -> HookResult:
        scope = self._retries.scope(event)
        operations = OperationStore(scope, event, self._settings)
        with scope.locked():
            state = scope.load()
            previous = operations.get(state)
            if previous is None:
                raise ValueError("UNKNOWN: no confirmed PreToolUse for this operation")
            project = self._settings.project
            paths = checked_paths(
                event, self._checker.applicable, project.path if project else None
            )
            current = self._snapshots.capture(paths, event["cwd"], event["tool_use_id"])
            files = fingerprints(current)
            replay = operations.replay_verification(previous, files)
            if replay is not None:
                return replay
            result = previous.result
            if result.status == HookStatus.PREPARED:
                state, result = self._verify(
                    current, state, operations.snapshot_path, previous.files
                )
                self._snapshots.verify_unchanged(current, "verification")
            return operations.save(state, result, files, completed=True)

    def _verify(
        self,
        current: Snapshot,
        state: AttemptState,
        path: Path,
        baseline: dict[str, str | None],
    ) -> tuple[AttemptState, HookResult]:
        maximum = self._settings.max_attempts
        with self._snapshots.consume(path) as snapshot:
            if fingerprints(snapshot) != baseline:
                raise ValueError("Snapshot content differs from confirmed baseline")
            if state.consecutive_failed_attempts >= maximum:
                return state, HookResult(
                    HookStatus.CHECK_FAILED, failure_reason(state, maximum)
                )
            warnings: list[str] = []
            try:
                regressions = self._checker.check(
                    snapshot, current, on_unavailable=warnings.append
                )
            except AnalyzerExecutionError as exc:
                return state, HookResult(HookStatus.CHECK_UNAVAILABLE, str(exc))
            if regressions is None:
                return state, HookResult(
                    HookStatus.NOT_APPLICABLE, "No checked file content changed"
                )
        return self._outcome(state, regressions, warnings)

    def _outcome(
        self, state: AttemptState, regressions: list[ToolFinding], warnings: list[str]
    ) -> tuple[AttemptState, HookResult]:
        if warnings and not regressions:
            return state, HookResult(HookStatus.CHECK_UNAVAILABLE, "\n".join(warnings))
        if not regressions:
            return replace(
                state, consecutive_failed_attempts=0, last_failure=None
            ), HookResult(
                HookStatus.PASS, "Before/after comparison completed without regressions"
            )
        updated = replace(
            state,
            consecutive_failed_attempts=state.consecutive_failed_attempts + 1,
            last_failure="\n".join((build_reason(regressions), *warnings)),
        )
        return updated, HookResult(
            HookStatus.CHECK_FAILED,
            failure_reason(updated, self._settings.max_attempts),
        )
