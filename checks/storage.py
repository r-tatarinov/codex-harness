import json
import os
import stat
import tempfile
from contextlib import suppress
from pathlib import Path
from typing import Any


class AtomicFile:
    def __init__(self, path: Path, *, verbatim: bool = False) -> None:
        self.path = path
        self._verbatim = verbatim

    def read_json(self) -> Any:
        return json.loads(self.read_text())

    def read_text(self) -> str:
        if self._verbatim:
            return self.path.read_bytes().decode("utf-8")
        return self.path.read_text(encoding="utf-8")

    def write_json(self, value: object) -> None:
        self.write_text(json.dumps(value, ensure_ascii=False))

    def write_text(self, text: str, *, exclusive: bool = False) -> None:
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=self.path.parent, delete=False
            ) as file:
                temporary = Path(file.name)
                file.write(self.encoded(text))
                if self._verbatim and not exclusive:
                    temporary.chmod(stat.S_IMODE(self.path.stat().st_mode))
                file.flush()
                os.fsync(file.fileno())
            self._commit(temporary, exclusive)
        finally:
            if temporary is not None:
                with suppress(OSError):
                    temporary.unlink(missing_ok=True)

    def encoded(self, text: str) -> bytes:
        if not self._verbatim:
            text = text.replace("\n", os.linesep)
        return text.encode("utf-8")

    def _commit(self, temporary: Path, exclusive: bool) -> None:
        if exclusive:
            with suppress(FileExistsError):
                os.link(temporary, self.path)
            return
        temporary.replace(self.path)

    def backup_to(self, path: Path) -> None:
        with suppress(FileExistsError):
            os.link(self.path, path)
