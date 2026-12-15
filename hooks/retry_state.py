import json
import os
from collections import Counter
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import asdict
from pathlib import Path

from codex_harness.hooks.parsing import RetryDocument
from codex_harness.hooks.validation import HookInput

from ..checks.analyzers.schema import ToolFinding
from ..checks.locking import FileLock
from ..checks.storage import AtomicFile
from .schema import AttemptState


class RetryScope:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.reporting = os.environ.get("HARNESS_REPORT_CHECKS") == "1"
        self._parser = RetryDocument(path.name)
        self._attempts = AtomicFile(path / "attempts.json")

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
            records = AtomicFile(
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


class RetryStore:
    INPUT = HookInput
    SCOPE = RetryScope

    def __init__(self, root: Path, environment: Mapping[str, str]) -> None:
        self._root = root
        self._environment = environment

    def scope(self, event: dict) -> RetryScope:
        if "agent_id" in event or "agent_type" in event:
            raise ValueError(
                "Subagent retry scope unavailable: shared retry budget for subagents is not supported without a reliable root turn identifier"
            )
        session = event.get("session_id")
        if session is None:
            session = self._environment.get("CODEX_THREAD_ID")
        if session is None:
            session = self._environment.get("CODEX_SESSION_ID")
        values = [
            self.INPUT.identifier(session, "session_id"),
            str(event["cwd"]),
            self.INPUT.identifier(event.get("turn_id"), "turn_id"),
        ]
        encoded = json.dumps(values, ensure_ascii=False, separators=(",", ":"))
        return self.SCOPE(self._root / "retry" / self.INPUT.digest(encoded))
