import json
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO


class RolloutFile:
    SETTINGS_WINDOW = 1024 * 1024

    def __init__(self, path: Path, home: Path) -> None:
        if (
            path.suffix != ".jsonl"
            or not any(
                path.is_relative_to(home / name)
                for name in ("sessions", "archived_sessions")
            )
            or path.resolve(strict=True) != path
        ):
            raise ValueError("Unsupported Codex history path")
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Invalid history file")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise ValueError("Unexpected history owner")
        self.path = path
        self.info = info

    def service_tier(self, thread_id: str) -> str | None:
        with self.open() as stream:
            stream.seek(max(0, self.info.st_size - self.SETTINGS_WINDOW))
            tail = stream.read(self.SETTINGS_WINDOW)
        for line in reversed(tail.splitlines()):
            if b'"thread_settings_applied"' not in line[:384]:
                continue
            entry = json.loads(line)
            if entry["type"] != "event_msg":
                continue
            event = entry["payload"]
            if (
                event["type"] == "thread_settings_applied"
                and event["thread_id"] == thread_id
            ):
                tier = event["thread_settings"]["service_tier"]
                return (
                    tier
                    if tier in {"fast", "priority", "standard", "default"}
                    else None
                )
        return None

    @contextmanager
    def open(self) -> Iterator[BinaryIO]:
        with self.path.open("rb") as stream:
            if not os.path.samestat(self.info, os.fstat(stream.fileno())):
                raise ValueError("History changed")
            yield stream
