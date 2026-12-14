import errno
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
    def held(self, *, blocking: bool = True) -> Iterator[None]:
        with self._path.open("a+b") as file:
            self._acquire(file, blocking=blocking)
            try:
                yield
            finally:
                self._release(file)

    def _acquire(self, file: BinaryIO, *, blocking: bool = True) -> None:
        if os.name != "nt":
            flags = self._backend.LOCK_EX
            if not blocking:
                flags |= self._backend.LOCK_NB
            self._backend.flock(file.fileno(), flags)
            return
        if file.tell() == 0:
            file.write(b"0")
            file.flush()
        file.seek(0)
        mode = self._backend.LK_LOCK if blocking else self._backend.LK_NBLCK
        try:
            self._backend.locking(file.fileno(), mode, 1)
        except OSError as exc:
            if not blocking and exc.errno in (
                errno.EACCES,
                errno.EAGAIN,
                errno.EDEADLK,
            ):
                raise BlockingIOError("File is locked") from exc
            raise

    def _release(self, file: BinaryIO) -> None:
        if os.name != "nt":
            self._backend.flock(file.fileno(), self._backend.LOCK_UN)
            return
        file.seek(0)
        self._backend.locking(file.fileno(), self._backend.LK_UNLCK, 1)
