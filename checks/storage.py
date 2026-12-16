import json
import os
import tempfile
from contextlib import suppress
from pathlib import Path
from typing import Any


class AtomicFile:
    def __init__(self, path: Path) -> None:
        self.path = path

    def read_json(self) -> Any:
        return json.loads(self.read_text())

    def read_text(self) -> str:
        return self.path.read_text(encoding="utf-8")

    def write_json(self, value: object) -> None:
        self.write_text(json.dumps(value, ensure_ascii=False))

    def write_text(self, text: str, *, exclusive: bool = False) -> None:
        self.write_bytes(self.encoded(text), exclusive=exclusive)

    def write_bytes(
        self, content: bytes, *, exclusive: bool = False, mode: int | None = None
    ) -> None:
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=self.path.parent, delete=False
            ) as file:
                temporary = Path(file.name)
                file.write(content)
                file.flush()
                if mode is not None:
                    os.chmod(temporary, mode)
                os.fsync(file.fileno())
            self._commit(temporary, exclusive)
        finally:
            if temporary is not None:
                with suppress(OSError):
                    temporary.unlink(missing_ok=True)

    def _commit(self, temporary: Path, exclusive: bool) -> None:
        if exclusive:
            with suppress(FileExistsError):
                os.link(temporary, self.path)
            return
        temporary.replace(self.path)

    def backup_to(self, path: Path) -> None:
        with suppress(FileExistsError):
            os.link(self.path, path)

    @staticmethod
    def encoded(text: str) -> bytes:
        return text.replace("\n", os.linesep).encode("utf-8")
