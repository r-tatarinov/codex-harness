import hashlib
import json
import os
import stat
from dataclasses import asdict
from pathlib import Path
from typing import BinaryIO

from ..checks.config.defaults import ENGINEERING_GUIDELINES
from ..checks.locking import FileLock
from ..checks.storage import AtomicFile
from .schema import GuidanceCursor
from .validation import HookInput


class EngineeringGuidance:
    INPUT = HookInput
    FILE = AtomicFile
    MAX_SCAN = 8 * 1024 * 1024
    MAX_LINE = 1024 * 1024
    MAX_ENTRIES = 512

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()

    def context(self, event: dict, prepared: tuple[str, str] | None = None) -> str:
        text = ENGINEERING_GUIDELINES.read_text("utf-8").strip()
        try:
            if prepared is not None:
                self._prepare(event, *prepared)
            path = self._transcript(event)
            if path is None:
                return text
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            lock = self.directory / "guidance.lock"
            if self.directory.resolve() != self.directory or lock.is_symlink():
                return text
            with FileLock(lock).held(blocking=False):
                present = self._inspect(path, event, text)
            return text if not present else ""
        except (OSError, ValueError, TypeError, KeyError):
            return text

    def baseline(self, event: dict, policy: str) -> str | None:
        file = self._preparation(event)
        try:
            if self.directory.resolve() != self.directory or file.path.is_symlink():
                return None
            raw = file.read_json()
            scope = raw["scope"]
            self.INPUT.validate_fingerprint(scope, "prepared guidance scope")
            return scope if raw["policy"] == policy else None
        except (OSError, ValueError, TypeError, KeyError):
            return None

    def _prepare(self, event: dict, policy: str, scope: str) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        file = self._preparation(event)
        if self.directory.resolve() != self.directory or file.path.is_symlink():
            raise ValueError("Invalid guidance preparation location")
        file.write_json({"policy": policy, "scope": scope})

    def _preparation(self, event: dict) -> AtomicFile:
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

    def _inspect(self, path: Path, event: dict, text: str) -> bool:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or (
            hasattr(os, "getuid") and info.st_uid != os.getuid()
        ):
            return False
        session = self.INPUT.identifier(event.get("session_id"), "session_id")
        key = self.INPUT.digest(
            json.dumps([session, str(event["cwd"]), str(path), text])
        )
        file = self.FILE(self.directory / f"{key}.json")
        if file.path.is_symlink():
            return False
        with path.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                return False
            header = json.loads(stream.readline(self.MAX_LINE))
            if (
                not isinstance(header, dict)
                or header.get("type") != "session_meta"
                or header["payload"]["id"] != session
            ):
                return False
            start = stream.tell()
            cursor = self._cursor(file, info, stream)
            offset = cursor.offset if cursor is not None else start
            present = cursor.present if cursor is not None else False
            if info.st_size - offset > self.MAX_SCAN:
                stream.seek(info.st_size - self.MAX_SCAN)
                stream.readline(self.MAX_LINE)
                offset, present = stream.tell(), False
            stream.seek(offset)
            offset, present = self._scan(stream, text, present)
            saved = GuidanceCursor(
                info.st_dev, info.st_ino, offset, self._anchor(stream, offset), present
            )
        file.write_json(asdict(saved))
        self._prune(file.path)
        return present

    def _cursor(
        self, file: AtomicFile, info: os.stat_result, stream: BinaryIO
    ) -> GuidanceCursor | None:
        try:
            cursor = GuidanceCursor.parse(file.read_json())
        except (OSError, ValueError, TypeError):
            return None
        if (
            (cursor.device, cursor.inode) != (info.st_dev, info.st_ino)
            or cursor.offset > info.st_size
            or cursor.anchor != self._anchor(stream, cursor.offset)
        ):
            return None
        return cursor

    def _scan(self, stream: BinaryIO, text: str, present: bool) -> tuple[int, bool]:
        start = stream.tell()
        while stream.tell() - start < self.MAX_SCAN:
            offset = stream.tell()
            line = stream.readline(self.MAX_LINE)
            if not line:
                return offset, present
            if not line.endswith(b"\n"):
                if len(line) < self.MAX_LINE:
                    return offset, False
                present = False
                while (
                    not line.endswith(b"\n") and stream.tell() - start < self.MAX_SCAN
                ):
                    line = stream.readline(self.MAX_LINE)
                    if not line:
                        return stream.tell(), False
                if not line.endswith(b"\n"):
                    return stream.tell(), False
                continue
            try:
                entry = json.loads(line)
                present = self._accept(entry, text, present)
            except (ValueError, KeyError, TypeError, AttributeError):
                present = False
        return stream.tell(), False

    def _accept(self, entry: dict, text: str, present: bool) -> bool:
        kind, body = entry["type"], entry["payload"]
        if kind == "compacted":
            history = body.get("replacement_history", [])
            return isinstance(history, list) and any(
                isinstance(item, dict) and self._contains(item.get("item", item), text)
                for item in history
            )
        if kind == "event_msg" and body.get("type") == "thread_rolled_back":
            return False
        if kind == "response_item" and self._contains(body, text):
            return True
        if kind not in {
            "response_item",
            "turn_context",
            "event_msg",
            "session_meta",
            "token_usage_record",
            "world_state",
        }:
            return False
        return present

    def _contains(self, item: dict, text: str) -> bool:
        if item.get("type") != "message" or item.get("role") != "developer":
            return False
        return any(
            part.get("type") == "input_text" and part.get("text") == text
            for part in item["content"]
        )

    def _anchor(self, stream: BinaryIO, offset: int) -> str:
        stream.seek(max(0, offset - 128))
        return hashlib.sha256(stream.read(min(offset, 128))).hexdigest()

    def _prune(self, current: Path) -> None:
        paths = sorted(
            self.directory.glob("*.json"), key=lambda path: path.stat().st_mtime
        )
        for path in paths[: max(0, len(paths) - self.MAX_ENTRIES)]:
            if path != current and len(path.stem) == 64:
                path.unlink(missing_ok=True)
