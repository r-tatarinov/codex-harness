import os
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import asdict
from pathlib import Path

from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.file_lock import FileLock

from .attempt_state import AttemptState
from .retry_document import RetryDocument


class RetryScope:
    ATOMIC_FILE = AtomicFile
    RETRY_DOCUMENT = RetryDocument

    def __init__(self, path: Path) -> None:
        self.path = path
        self.reporting = os.environ.get("HARNESS_REPORT_CHECKS") == "1"
        self._parser = self.RETRY_DOCUMENT(path.name)
        self.request = self.ATOMIC_FILE(path / "request.json")
        self._attempts = self.ATOMIC_FILE(path / "attempts.json")

    @contextmanager
    def locked(self, *, blocking: bool = True) -> Iterator[None]:
        self.path.mkdir(parents=True, exist_ok=True)
        with FileLock(self.path / "scope.lock").held(blocking=blocking):
            yield

    def report(
        self,
        after: list[ToolFinding],
        regressions: list[ToolFinding],
        *,
        project: bool = False,
        incomplete: bool,
    ) -> None:
        if not self.reporting:
            return
        with suppress(OSError, ValueError, TypeError):
            records = self.ATOMIC_FILE(
                self.path / ("project-results.json" if project else "file-results.json")
            )
            items = [asdict(item) | {"new": True} for item in regressions[:5000]]
            fresh = Counter(regressions)
            for item in after:
                if len(items) == 5000:
                    break
                if fresh[item]:
                    fresh[item] -= 1
                else:
                    items.append(asdict(item) | {"new": False})
            records.write_json(
                {
                    "items": items,
                    "status": "incomplete" if incomplete else "complete",
                    "total": len(after),
                }
            )

    def load(self) -> AttemptState:
        try:
            state = self._attempts.read_json()
        except FileNotFoundError:
            return AttemptState()
        return self._parser.parse_attempts(state)

    def save(self, state: AttemptState) -> None:
        self._attempts.write_json({"schema_version": 2, **asdict(state)})
