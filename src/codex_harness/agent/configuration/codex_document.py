from pathlib import Path

import tomlkit

from codex_harness.checks.atomic_file import AtomicFile


class CodexDocument:
    FILE = AtomicFile

    def __init__(self, path: Path) -> None:
        self.path = path

    def edits(self, previous: str, proposed: str) -> list[dict]:
        old, new = (tomlkit.parse(text).unwrap() for text in (previous, proposed))
        return [
            {"keyPath": key, "value": new.get(key), "mergeStrategy": "replace"}
            for key in sorted(old.keys() | new.keys())
            if old.get(key) != new.get(key)
        ]

    def write(self, text: str, expected: str) -> None:
        if self.read() != expected:
            raise ValueError("Codex configuration changed. Refresh the preview.")
        self.path.parent.mkdir(exist_ok=True)
        if self.path.parent.resolve() != self.path.parent:
            raise ValueError("Symlinked Codex configuration is unsupported")
        file = self.FILE(self.path)
        if expected:
            file.backup_to(self.path.with_suffix(self.path.suffix + ".bak"))
        mode = self.path.stat().st_mode & 0o777 if self.path.is_file() else 0o600
        file.write_bytes(file.encoded(text), mode=mode)

    def read(self) -> str:
        if self.path.resolve() != self.path:
            raise ValueError("Symlinked Codex configuration is unsupported")
        if not self.path.exists():
            return ""
        return self.path.read_text(encoding="utf-8")
