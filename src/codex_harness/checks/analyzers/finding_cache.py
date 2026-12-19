import hashlib
import json
import stat
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile

from .tool_finding import ToolFinding


class FindingCache:
    ATOMIC_FILE = AtomicFile
    LIMIT = 128 * 1024 * 1024
    RECORD_LIMIT = 1024 * 1024

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def read(self, key: str) -> list[ToolFinding] | None:
        file = self.ATOMIC_FILE(self.directory / f"{key}.json")
        try:
            if self.directory.resolve() != self.directory or file.path.is_symlink():
                return None
            info = file.path.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > self.RECORD_LIMIT:
                return None
            record = file.read_json()
            if not isinstance(record, dict) or record.get("key") != key:
                return None
            rows = record.get("findings")
            if (
                record.get("digest")
                != hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
            ):
                return None
            if not isinstance(rows, list) or not all(
                isinstance(row, dict) for row in rows
            ):
                return None
            return [ToolFinding(**row) for row in rows]
        except (OSError, ValueError, TypeError, KeyError, RuntimeError):
            return None

    def write(self, key: str, findings: list[ToolFinding]) -> None:
        with suppress(OSError, RuntimeError):
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self.directory.resolve() != self.directory:
                return
            file = self.ATOMIC_FILE(self.directory / f"{key}.json")
            rows = [asdict(item) for item in findings]
            text = json.dumps(
                {
                    "key": key,
                    "findings": rows,
                    "digest": hashlib.sha256(
                        json.dumps(rows, sort_keys=True).encode()
                    ).hexdigest(),
                },
                ensure_ascii=False,
            )
            if len(text.encode("utf-8")) <= self.RECORD_LIMIT:
                file.write_text(text)

    def trim(self) -> None:
        with suppress(OSError, RuntimeError):
            if self.directory.resolve() != self.directory:
                return
            files = sorted(
                (
                    file
                    for file in self.directory.glob("*.json")
                    if len(file.stem) == 64
                    and all(char in "0123456789abcdef" for char in file.stem)
                    and not file.is_symlink()
                ),
                key=lambda file: file.stat().st_mtime,
                reverse=True,
            )
            total = 0
            for file in files:
                total += max(4096, file.stat().st_size)
                if total > self.LIMIT:
                    file.unlink(missing_ok=True)
