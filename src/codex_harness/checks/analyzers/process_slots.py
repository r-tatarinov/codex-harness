import os
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager

from codex_harness.checks.config.paths import HARNESS_ROOT
from codex_harness.checks.file_lock import FileLock


class ProcessSlots:
    COUNT = 2
    MAX_WORKERS = 4

    def __init__(self) -> None:
        self.directory = HARNESS_ROOT.resolve() / "processes"

    @contextmanager
    def held(self, deadline: float, *, pooled: bool = False) -> Iterator[None]:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.directory.resolve() != self.directory:
            raise ValueError("Symlinked analyzer process storage is unsupported")
        groups = tuple(
            (index, self.COUNT) if pooled else (index,) for index in range(self.COUNT)
        )
        while time.monotonic() < deadline:
            for group in groups:
                with ExitStack() as release:
                    if self._claim(group, release):
                        yield
                        return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        raise TimeoutError(
            "Analyzer execution budget expired waiting for a process slot"
        )

    def _claim(self, group: tuple[int, ...], release: ExitStack) -> bool:
        try:
            for index in group:
                lock = FileLock(self.directory / f"slot-{index}.lock")
                release.enter_context(lock.held(blocking=False))
        except BlockingIOError:
            return False
        return True

    @property
    def workers(self) -> int:
        affinity = getattr(os, "sched_getaffinity", None)
        cpus = len(affinity(0)) if affinity else (os.cpu_count() or 1)
        return min(self.MAX_WORKERS, cpus)
