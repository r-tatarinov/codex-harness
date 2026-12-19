from collections.abc import Callable
from pathlib import Path

from codex_harness.checks.analyzers.analyzer_orchestrator import AnalyzerOrchestrator
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.regression_policy import RegressionPolicy

from .snapshot import Snapshot
from .snapshot_store import SnapshotStore


class SnapshotChecker:
    def __init__(
        self,
        orchestrator: AnalyzerOrchestrator,
        regression_policy: RegressionPolicy,
        snapshots: SnapshotStore,
    ) -> None:
        self._orchestrator = orchestrator
        self._regression_policy = regression_policy
        self._snapshots = snapshots

    def applicable(self, path: Path) -> bool:
        return self._orchestrator.applicable(path)

    def check(
        self,
        snapshot: Snapshot,
        current: Snapshot,
        *,
        on_unavailable: Callable[[str], None] | None = None,
        on_findings: Callable[[list[ToolFinding]], None] | None = None,
    ) -> list[ToolFinding] | None:
        changed = self._snapshots.changed_paths(snapshot, current)
        if not changed:
            return None
        documents = current.documents(changed)
        before = self._baseline(
            snapshot, {str(document.path) for document in documents}
        )
        after = self._orchestrator.analyze_documents(
            documents, on_unavailable=on_unavailable
        )
        regressions = self._regression_policy.compare(before, after)
        if on_findings is not None:
            on_findings(after)
        return regressions

    def _baseline(self, snapshot: Snapshot, surviving: set[str]) -> list[ToolFinding]:
        if snapshot.findings is not None:
            return [item for item in snapshot.findings if item.path in surviving]
        documents = snapshot.documents(surviving)
        return self._orchestrator.analyze_documents(documents, baseline=True)
