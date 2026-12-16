import os
import signal
import subprocess
import tempfile
import time
from collections.abc import Iterator, Mapping
from contextlib import ExitStack, contextmanager, suppress
from pathlib import Path
from typing import BinaryIO

from ..config.paths import HARNESS_ROOT
from ..locking import FileLock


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


class AnalyzerProcess:
    SLOTS = ProcessSlots
    OUTPUT_LIMIT = 64 * 1024 * 1024

    def __init__(
        self, environment: Mapping[str, str] | None = None, *, pooled: bool = False
    ) -> None:
        self.slots = self.SLOTS()
        self.pooled = pooled
        self.environment = dict(environment) if environment is not None else {}

    def run(
        self, command: list[str], payload: str | None, root: str | Path, timeout: float
    ) -> subprocess.CompletedProcess[str]:
        deadline = time.monotonic() + timeout
        with self.slots.held(deadline, pooled=self.pooled):
            return self._execute(command, payload, root, deadline)

    def _execute(
        self, command: list[str], payload: str | None, root: str | Path, deadline: float
    ) -> subprocess.CompletedProcess[str]:
        with (
            tempfile.TemporaryFile(mode="w+", encoding="utf-8", newline="") as source,
            tempfile.TemporaryFile() as output,
            tempfile.TemporaryFile() as error,
        ):
            if payload is not None:
                source.write(payload)
                source.seek(0)
            with subprocess.Popen(
                command,
                stdin=source,
                stdout=output,
                stderr=error,
                encoding="utf-8",
                cwd=root,
                env=os.environ | {"PYTHONUTF8": "1"} | self.environment,
                start_new_session=os.name != "nt",
            ) as process:
                try:
                    self._wait(process, output, error, deadline)
                finally:
                    if os.name != "nt" or process.poll() is None:
                        self._terminate(process)
                    process.wait(timeout=5)
                return subprocess.CompletedProcess(
                    command,
                    process.returncode,
                    self._read(output),
                    self._read(error),
                )

    def _wait(
        self,
        process: subprocess.Popen[str],
        output: BinaryIO,
        error: BinaryIO,
        deadline: float,
    ) -> None:
        timeout = max(0, deadline - time.monotonic())
        while True:
            if (
                max(os.fstat(output.fileno()).st_size, os.fstat(error.fileno()).st_size)
                > self.OUTPUT_LIMIT
            ):
                raise RuntimeError("Analyzer output exceeded 64 MiB")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(process.args, timeout)
            try:
                process.wait(timeout=min(remaining, 0.25))
                return
            except subprocess.TimeoutExpired:
                continue

    def _read(self, file: BinaryIO) -> str:
        if os.fstat(file.fileno()).st_size > self.OUTPUT_LIMIT:
            raise RuntimeError("Analyzer output exceeded 64 MiB")
        file.seek(0)
        data = file.read(self.OUTPUT_LIMIT + 1)
        if len(data) > self.OUTPUT_LIMIT:
            raise RuntimeError("Analyzer output exceeded 64 MiB")
        return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")

    def _terminate(self, process: subprocess.Popen[str]) -> None:
        if os.name != "nt":
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                return
            deadline = time.monotonic() + 0.1
            while time.monotonic() < deadline:
                process.poll()
                try:
                    os.killpg(process.pid, 0)
                except ProcessLookupError:
                    return
                time.sleep(0.01)
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            return
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        finally:
            process.kill()
