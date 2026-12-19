import json
import os
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config.defaults import ENGINEERING_GUIDELINES
from codex_harness.checks.file_lock import FileLock
from codex_harness.hooks.hook_input import HookInput

from .guidance_index import GuidanceIndex


class EngineeringGuidance:
    GUIDANCE_INDEX = GuidanceIndex
    INPUT = HookInput
    FILE = AtomicFile

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.index = self.GUIDANCE_INDEX(directory)
        self.home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()

    def context(self, event: dict, request: tuple[str, str] | None = None) -> str:
        text = ENGINEERING_GUIDELINES.read_text("utf-8").strip()
        try:
            if request is not None:
                self._remember(event, *request)
            path = self._transcript(event)
            if path is None:
                return text
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            lock = self.directory / "guidance.lock"
            if self.directory.resolve() != self.directory or lock.is_symlink():
                return text
            with FileLock(lock).held(blocking=False):
                present = self.index.contains(path, event, text)
            return "" if present else text
        except (OSError, ValueError, TypeError, KeyError):
            return text

    def request_scope(self, event: dict, policy: str) -> str | None:
        file = self._scope_file(event)
        try:
            if self.directory.resolve() != self.directory or file.path.is_symlink():
                return None
            raw = file.read_json()
            scope = raw["scope"]
            self.INPUT.validate_fingerprint(scope, "guidance scope")
            return scope if raw["policy"] == policy else None
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def _remember(self, event: dict, policy: str, scope: str) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        file = self._scope_file(event)
        if self.directory.resolve() != self.directory or file.path.is_symlink():
            raise ValueError("Invalid guidance preparation location")
        file.write_json({"policy": policy, "scope": scope})

    def _scope_file(self, event: dict) -> AtomicFile:
        session = self.INPUT.identifier(event.get("session_id"), "session_id")
        key = self.INPUT.digest(json.dumps([session, str(event["cwd"])]))
        return self.FILE(self.directory / f"{key}.ready")

    def _transcript(self, event: dict) -> Path | None:
        value = event.get("transcript_path")
        if not isinstance(value, str):
            return None
        path = Path(value)
        if path.resolve() != path or not any(
            path.is_relative_to(self.home / name)
            for name in ("sessions", "archived_sessions")
        ):
            return None
        return path
