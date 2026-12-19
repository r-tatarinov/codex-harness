import os
import secrets
import select
import socket
import subprocess
import sys
import time
from contextlib import suppress
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import BinaryIO, cast

from codex_harness import __version__
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.file_lock import FileLock
from codex_harness.panel_busy_error import PanelBusyError

from .activation_state import ActivationState
from .panel_client import PanelClient
from .panel_startup import PanelStartup
from .ui_schema import WINDOWS_NO_WINDOW


class ActivationListener:
    ATOMIC_FILE = AtomicFile
    PANEL_STARTUP = PanelStartup
    CLIENT = PanelClient

    def __init__(self, port: int) -> None:
        self.port = port
        self.directory = HARNESS_ROOT / "ui"
        self.record = self.ATOMIC_FILE(self.directory / f"activation-{port}.json")
        self.identity = secrets.token_urlsafe(32)
        self.startup = self.PANEL_STARTUP(port)
        self.failed_starts = 0

    def run(self) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with FileLock(self.directory / f"activation-{self.port}.lock").held(
            blocking=False
        ):
            self._serve()

    def _serve(self) -> None:
        process = None
        with socket.create_server(("127.0.0.1", self.port)) as listener:
            (self.directory / f"server-{self.port}.json").unlink(missing_ok=True)
            self.record.write_json(
                asdict(ActivationState(self.identity, __version__, os.getpid()))
            )
            try:
                process = self._wait_for_requests(listener)
            finally:
                if self._active():
                    self.record.path.unlink()
        if process is not None:
            process.wait()

    def _wait_for_requests(self, listener: socket.socket) -> subprocess.Popen | None:
        process = None
        running_version = None
        while self._active():
            if process is not None:
                if self._running(process, running_version):
                    continue
                self._finished(process)
                process = None
            if not self.startup.enabled:
                break
            if select.select([listener], [], [], 1)[0] and self._active():
                running_version = self._installed_version()
                if running_version is None:
                    continue
                process = self._start_backend(listener)
        return process

    def _start_backend(self, listener: socket.socket) -> subprocess.Popen:
        executable = Path(sys.executable)
        windows = os.name == "nt"
        if windows and executable.name.lower() == "pythonw.exe":
            executable = executable.with_name("python.exe")
        command = [
            str(executable),
            "-I",
            "-c",
            "from codex_harness.desktop.activation_cli import backend; backend()",
            str(self.port),
            str(listener.fileno()),
        ]
        log = self.directory / f"backend-{self.port}.log"
        if log.is_symlink():
            raise ValueError("Symlinked panel log is unsupported")
        descriptor = os.open(log, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
        with os.fdopen(descriptor, "ab") as output:
            process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE if windows else subprocess.DEVNULL,
                stdout=output,
                stderr=output,
                pass_fds=() if windows else (listener.fileno(),),
                creationflags=WINDOWS_NO_WINDOW if windows else 0,
            )
        if sys.platform == "win32":
            stream = cast(BinaryIO, process.stdin)
            stream.write(listener.share(process.pid))
            stream.close()
        return process

    def _running(self, process: subprocess.Popen, running_version: str | None) -> bool:
        try:
            process.wait(timeout=1)
            return False
        except subprocess.TimeoutExpired:
            pass
        if (self.directory / f"server-{self.port}.json").exists():
            self.failed_starts = 0
        current = self._installed_version()
        if self.startup.enabled and current is not None and current != running_version:
            try:
                client = self.CLIENT(self.port)
                client.stop()
            except PanelBusyError:
                return True
        return True

    def _finished(self, process: subprocess.Popen) -> None:
        failed = process.returncode != 0
        (self.directory / f"server-{self.port}.json").unlink(missing_ok=True)
        self.failed_starts = self.failed_starts + 1 if failed else 0
        if self.failed_starts >= 3:
            raise RuntimeError(
                "Panel backend failed to start three times; inspect the panel log"
            )
        if failed:
            time.sleep(1)

    def _installed_version(self) -> str | None:
        try:
            return version("codex-harness")
        except PackageNotFoundError:
            return None

    def _active(self) -> bool:
        with suppress(FileNotFoundError):
            return ActivationState(**self.record.read_json()).identity == self.identity
        return False
