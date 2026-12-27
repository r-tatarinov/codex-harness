import json
from collections.abc import Mapping
from pathlib import Path

from codex_harness.hooks.hook_input import HookInput
from codex_harness.hooks.retries.retry_scope import RetryScope


class RetryStore:
    INPUT = HookInput
    SCOPE = RetryScope

    def __init__(self, root: Path, environment: Mapping[str, str]) -> None:
        self._root = root
        self._environment = environment

    def scope(self, event: dict) -> RetryScope:
        session = event.get("session_id")
        if session is None:
            session = self._environment.get("CODEX_THREAD_ID")
        if session is None:
            session = self._environment.get("CODEX_SESSION_ID")
        values = self.INPUT.session_scope(event, session)
        values.append(self.INPUT.identifier(event.get("turn_id"), "turn_id"))
        encoded = json.dumps(values, ensure_ascii=False, separators=(",", ":"))
        return self.by_key(self.INPUT.digest(encoded))

    def by_key(self, key: str) -> RetryScope:
        return self.SCOPE(self._root / "retry" / key)
