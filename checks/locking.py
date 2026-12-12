import importlib
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO


class FileLock:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._backend = importlib.import_module(
            "msvcrt" if os.name == "nt" else "fcntl"
        )

    @contextmanager
    def held(self) -> Iterator[None]:
        with self._path.open("a+b") as file:
            self._acquire(file)
            try:
                yield
            finally:
                self._release(file)

    def _acquire(self, file: BinaryIO) -> None:
        if os.name != "nt":
            self._backend.flock(file.fileno(), self._backend.LOCK_EX)
            return
        if file.tell() == 0:
            file.write(b"0")
            file.flush()
        file.seek(0)
        self._backend.locking(file.fileno(), self._backend.LK_LOCK, 1)

    def _release(self, file: BinaryIO) -> None:
        if os.name != "nt":
            self._backend.flock(file.fileno(), self._backend.LOCK_UN)
            return
        file.seek(0)
        self._backend.locking(file.fileno(), self._backend.LK_UNLCK, 1)
