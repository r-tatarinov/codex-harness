from dataclasses import replace
from pathlib import Path

from codex_harness.checks.analyzers.analyzer_execution_error import (
    AnalyzerExecutionError,
)
from codex_harness.checks.analyzers.analyzer_orchestrator import AnalyzerOrchestrator
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.snapshots.snapshot import Snapshot
from codex_harness.checks.snapshots.snapshot_store import SnapshotStore
from codex_harness.hooks.hook_input import HookInput
from codex_harness.hooks.hook_result import HookResult
from codex_harness.hooks.hook_status import HookStatus
from codex_harness.hooks.retries.retry_store import RetryStore

from .operation_store import OperationStore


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
