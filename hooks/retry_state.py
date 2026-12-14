import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from ..checks.locking import FileLock
from ..checks.storage import AtomicFile
from .parsing import parse_attempts
from .schema import AttemptState
from .validation import digest, identifier


class RetryScope:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._attempts = AtomicFile(path / "attempts.json")

    @contextmanager
    def locked(self, *, blocking: bool = True) -> Iterator[None]:
        self.path.mkdir(parents=True, exist_ok=True)
        with FileLock(self.path / "scope.lock").held(blocking=blocking):
            yield

    def load(self) -> AttemptState:
        try:
            state = self._attempts.read_json()
        except FileNotFoundError:
            return AttemptState()
        return parse_attempts(state, self.path.name)

    def save(self, state: AttemptState) -> None:
        self._attempts.write_json({"schema_version": 2, **asdict(state)})


class RetryStore:
    def __init__(self, root: Path, environment: Mapping[str, str]) -> None:
        self._root = root
        self._environment = environment

    def scope(self, event: dict) -> RetryScope:
        if "agent_id" in event or "agent_type" in event:
            raise ValueError(
                "Subagent retry scope unavailable: shared retry budget for subagents "
                "is not supported without a reliable root turn identifier"
            )
        session = event.get("session_id")
        if session is None:
            session = self._environment.get("CODEX_THREAD_ID")
        if session is None:
            session = self._environment.get("CODEX_SESSION_ID")
        values = [
            identifier(session, "session_id"),
            str(event["cwd"]),
            identifier(event.get("turn_id"), "turn_id"),
        ]
        encoded = json.dumps(values, ensure_ascii=False, separators=(",", ":"))
        return RetryScope(self._root / "retry" / digest(encoded))
