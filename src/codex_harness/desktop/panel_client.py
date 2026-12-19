import time
from contextlib import suppress
from pathlib import Path
from urllib.error import URLError

from codex_harness import __version__
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.file_lock import FileLock

from .panel_connection import PanelConnection
from .panel_process import PanelProcess
from .panel_startup import PanelStartup


class PanelClient:
    ATOMIC_FILE = AtomicFile
    PANEL_CONNECTION = PanelConnection
    PANEL_PROCESS = PanelProcess
    PANEL_STARTUP = PanelStartup

    def __init__(self, port: int | None, directory: Path | None = None) -> None:
        self.startup = self.PANEL_STARTUP(port)
        self.port = self.startup.port
        self.directory = directory if directory is not None else HARNESS_ROOT / "ui"
        self.connection = self.PANEL_CONNECTION(
            self.port, self.ATOMIC_FILE(self.directory / f"server-{self.port}.json")
        )
        self.process = self.PANEL_PROCESS(self.directory, self.connection)

    def start(self, cwd: Path | None, *, mode: str = "ui") -> str:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.startup.configure()
        with FileLock(self.directory / f"start-{self.port}.lock").held():
            self._ensure_backend(cwd)
            result = self.connection.request(
                "/application/open",
                {"cwd": str(cwd.resolve()) if cwd else None, "mode": mode},
            )
        url = result["url"]
        if not isinstance(url, str):
            raise TypeError("Invalid panel launch response")
        return url

    def listen(self) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with FileLock(self.directory / f"start-{self.port}.lock").held():
            if self.process.listener_running():
                return
            self.stop()
            self.process.spawn(None, activation=True)

    def restart_listener(self) -> None:
        with FileLock(self.directory / f"start-{self.port}.lock").held():
            self.process.activation.path.unlink(missing_ok=True)
            self.stop()
            deadline = time.monotonic() + 10
            while self.process.listener_running():
                if time.monotonic() >= deadline:
                    raise RuntimeError("Previous panel listener did not stop")
                time.sleep(0.1)
            self.process.spawn(None, activation=True)

    def verify_activation(self) -> None:
        self.connection.wake()
        status = self.connection.status()
        if status is None or status["version"] != __version__:
            raise RuntimeError("The updated panel failed its activation check")
        self.stop()

    def _ensure_backend(self, cwd: Path | None) -> None:
        status = self.connection.status()
        if status is not None and status["version"] != __version__:
            self.stop()
            status = None
        if status is not None:
            return
        if self.startup.enabled:
            self._activate()
            return
        self.process.spawn(cwd)

    def stop(self) -> None:
        original = self.connection.status()
        if original is None:
            return
        with suppress(ConnectionError, URLError, TimeoutError):
            self.connection.request("/application/stop", {"confirmed": True})
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                current = self.connection.read_instance()
            except FileNotFoundError:
                return
            if current.identity != original["identity"]:
                return
            time.sleep(0.1)
        raise RuntimeError("Panel is still stopping; let its active requests finish")

    def _activate(self) -> None:
        if self.process.listener_running():
            try:
                self.connection.wake()
                return
            except URLError:
                pass
        self.process.spawn(None, activation=True)
        self.connection.wake()
