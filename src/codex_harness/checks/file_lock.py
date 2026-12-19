import errno
import importlib
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

BACKEND = importlib.import_module("msvcrt" if os.name == "nt" else "fcntl")


class FileLock:
    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def held(self, *, blocking: bool = True, timeout: float = 30) -> Iterator[None]:
        with self._path.open("a+b") as file:
            if blocking:
                self._wait(file, timeout)
            else:
                self._acquire(file, blocking=False)
            try:
                yield
            finally:
                self._release(file)

    def _wait(self, file: BinaryIO, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while True:
            try:
                self._acquire(file, blocking=False)
                return
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"Timed out waiting for Harness lock: {self._path}"
                    ) from None
                time.sleep(0.05)

    def _acquire(self, file: BinaryIO, *, blocking: bool = True) -> None:
        if os.name != "nt":
            flags = BACKEND.LOCK_EX
            if not blocking:
                flags |= BACKEND.LOCK_NB
            BACKEND.flock(file.fileno(), flags)
            return
        file.seek(0, os.SEEK_END)
        if file.tell() == 0:
            file.write(b"0")
            file.flush()
        file.seek(0)
        mode = BACKEND.LK_LOCK if blocking else BACKEND.LK_NBLCK
        try:
            BACKEND.locking(file.fileno(), mode, 1)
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
            BACKEND.flock(file.fileno(), BACKEND.LOCK_UN)
            return
        file.seek(0)
        BACKEND.locking(file.fileno(), BACKEND.LK_UNLCK, 1)
