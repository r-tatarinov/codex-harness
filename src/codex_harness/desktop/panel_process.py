import os
import subprocess
import sys
import time
from pathlib import Path

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.file_lock import FileLock

from .activation_state import ActivationState
from .panel_connection import PanelConnection
from .ui_schema import WINDOWS_BACKGROUND_FLAGS


class PanelProcess:
    ATOMIC_FILE = AtomicFile

    def __init__(self, directory: Path, connection: PanelConnection) -> None:
        self.directory = directory
        self.connection = connection
        self.port = connection.port
        self.activation = self.ATOMIC_FILE(directory / f"activation-{self.port}.json")

    def spawn(self, cwd: Path | None, *, activation: bool = False) -> None:
        executable = Path(sys.executable)
        if os.name == "nt" and executable.name.lower() == "pythonw.exe":
            executable = executable.with_name("python.exe")
        command = [
            str(executable),
            "-c",
            "from codex_harness.cli import main; raise SystemExit(main())",
            "ui",
            "--activation-listener" if activation else "--background-child",
            "--no-browser",
            "--port",
            str(self.port),
        ]
        if cwd is not None:
            command.extend(("--cwd", str(cwd.resolve())))
        log = self.directory / f"server-{self.port}.log"
        if log.is_symlink():
            raise ValueError("Symlinked panel log is unsupported")
        previous = self._listener_identity() if activation else None
        descriptor = os.open(log, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
        with os.fdopen(descriptor, "ab") as output:
            process = subprocess.Popen(
                command,
                cwd=Path.home(),
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=output,
                start_new_session=os.name != "nt",
                creationflags=(WINDOWS_BACKGROUND_FLAGS if os.name == "nt" else 0),
            )
        if activation:
            self._wait_listener(process, log, previous)
        else:
            self._wait_ready(process, log)

    def _wait_listener(
        self, process: subprocess.Popen, log: Path, previous: str | None
    ) -> None:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            exited = process.poll() is not None
            identity = self._listener_identity()
            if (
                identity
                and (identity != previous or exited)
                and self.listener_running()
            ):
                return
            if exited:
                raise RuntimeError(f"Panel activation failed. Inspect {log}")
            time.sleep(0.1)
        raise RuntimeError(f"Panel activation timed out. Inspect {log}")

    def _listener_identity(self) -> str | None:
        try:
            return ActivationState(**self.activation.read_json()).identity
        except FileNotFoundError:
            return None

    def listener_running(self) -> bool:
        try:
            with FileLock(self.directory / f"activation-{self.port}.lock").held(
                blocking=False
            ):
                return False
        except BlockingIOError:
            return True

    def _wait_ready(self, process: subprocess.Popen, log: Path) -> None:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Panel failed to start. Inspect {log}")
            if self.connection.status() is not None:
                return
            time.sleep(0.1)
        raise RuntimeError(f"Panel startup timed out. Inspect {log}")
