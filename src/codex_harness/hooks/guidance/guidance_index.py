import hashlib
import json
import os
import stat
from dataclasses import asdict
from pathlib import Path
from typing import BinaryIO

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.hooks.hook_input import HookInput
from codex_harness.hooks.hook_status import HookStatus

from .guidance_cursor import GuidanceCursor


class GuidanceIndex:
    INPUT = HookInput
    FILE = AtomicFile
    MAX_SCAN = 8 * 1024 * 1024
    MAX_LINE = 1024 * 1024
    MAX_ENTRIES = 512

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def contains(self, path: Path, event: dict, text: str) -> bool:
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
        for part in item["content"]:
            if part.get("type") != "input_text":
                continue
            content = part.get("text", "")
            if content == text or (
                content.startswith(
                    (f"{HookStatus.CHECK_UNAVAILABLE}: ", "For this turn only, ")
                )
                and content.endswith("\n\n" + text)
            ):
                return True
        return False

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
