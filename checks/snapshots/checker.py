from collections.abc import Callable
from pathlib import Path

from ..analyzers.orchestrator import AnalyzerOrchestrator
from ..analyzers.schema import ToolFinding
from ..contracts import RegressionPolicy
from .parsing import snapshot_documents
from .schema import Snapshot
from .store import SnapshotStore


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
    ) -> list[ToolFinding] | None:
        changed = self._snapshots.changed_paths(snapshot, current)
        if not changed:
            return None
        documents = snapshot_documents(current, changed)
        before = self._baseline(
            snapshot, {str(document.path) for document in documents}
        )
        after = self._orchestrator.analyze_documents(
            documents, on_unavailable=on_unavailable
        )
        return self._regression_policy.compare(before, after)

    def _baseline(self, snapshot: Snapshot, surviving: set[str]) -> list[ToolFinding]:
        if snapshot.findings is not None:
            return [item for item in snapshot.findings if item.path in surviving]
        documents = snapshot_documents(snapshot, surviving)
        return self._orchestrator.analyze_documents(documents, baseline=True)
