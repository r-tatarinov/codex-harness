from dataclasses import replace
from pathlib import Path

from codex_harness.hooks.validation import HookInput

from ..checks.analyzers.errors import AnalyzerExecutionError
from ..checks.analyzers.orchestrator import AnalyzerOrchestrator
from ..checks.config.schema import QualityConfig
from ..checks.snapshots.schema import Snapshot
from ..checks.snapshots.store import SnapshotStore
from .operations import OperationStore
from .retry_state import RetryStore
from .schema import HookResult, HookStatus


class PreToolHook:
    INPUT = HookInput
    OPERATIONS = OperationStore

    def __init__(
        self,
        settings: QualityConfig,
        retries: RetryStore,
        snapshots: SnapshotStore,
        orchestrator: AnalyzerOrchestrator,
    ) -> None:
        self._settings = settings
        self._retries = retries
        self._snapshots = snapshots
        self._orchestrator = orchestrator

    def prepare_patch(self, event: dict) -> HookResult:
        scope = self._retries.scope(event)
        operations = self.OPERATIONS(scope, event, self._settings)
        with scope.locked():
            state = scope.load()
            previous = operations.get(state)
            project = self._settings.project
            paths = self.INPUT.checked_paths(
                event, self._orchestrator.applicable, project.path if project else None
            )
            maximum = self._settings.max_attempts
            if paths and state.consecutive_failed_attempts >= maximum:
                return HookResult(
                    HookStatus.CHECK_FAILED, state.failure_reason(maximum)
                )
            current = self._snapshots.capture(paths, event["cwd"], event["tool_use_id"])
            files = self.INPUT.fingerprints(current)
            if previous is not None:
                return operations.replay_preparation(previous, files)
            try:
                result = self._prepare_baseline(current, operations.snapshot_path)
            except AnalyzerExecutionError as exc:
                result = HookResult(HookStatus.CHECK_UNAVAILABLE, str(exc))
            self._snapshots.verify_unchanged(current, "baseline capture")
            return operations.save(state, result, files, completed=False)

    def _prepare_baseline(self, snapshot: Snapshot, path: Path) -> HookResult:
        if path.exists() or path.with_suffix(".processing").exists():
            raise ValueError("Unconfirmed or interrupted baseline already exists")
        if not snapshot.files:
            return HookResult(
                HookStatus.NOT_APPLICABLE, "No enabled file check applies"
            )
        if self._settings.project is not None:
            findings = self._orchestrator.analyze_documents(
                snapshot.documents(), baseline=True
            )
            snapshot = replace(snapshot, findings=tuple(findings))
        self._snapshots.write(path, snapshot)
        return HookResult(
            HookStatus.PREPARED, "Baseline captured; verification pending"
        )
