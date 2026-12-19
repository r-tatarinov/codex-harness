import os
import re
import sys

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT

from .desktop_launcher import DesktopLauncher
from .wsl_launcher import WslLauncher


class PanelStartup:
    ATOMIC_FILE = AtomicFile
    DESKTOP_LAUNCHER = DesktopLauncher
    WSL_LAUNCHER = WslLauncher

    def __init__(self, port: int | None = None) -> None:
        self.disabled = self.ATOMIC_FILE(HARNESS_ROOT / "ui/startup-disabled")
        self.port = port if port is not None else self._configured_port()
        self.launcher = (
            self.WSL_LAUNCHER(self.port)
            if sys.platform == "linux" and os.environ.get("WSL_DISTRO_NAME")
            else self.DESKTOP_LAUNCHER(self.port, startup=True)
        )

    def configure(self) -> None:
        if self.enabled:
            self.launcher.install()

    @property
    def enabled(self) -> bool:
        return not self.disabled.path.exists()

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self.launcher.install()
            self.disabled.path.unlink(missing_ok=True)
            return
        self.launcher.uninstall()
        self.disabled.path.parent.mkdir(parents=True, exist_ok=True)
        self.disabled.write_text("disabled\n")

    def _configured_port(self) -> int:
        for name in ("wsl-startup.json", "startup.json", "desktop.json"):
            record = self.ATOMIC_FILE(self.disabled.path.parent / name)
            if not record.path.is_file():
                continue
            command = record.read_json()["command"]
            if (
                not isinstance(command, list)
                or not all(isinstance(item, str) for item in command)
                or len(command) < 2
                or command[-2] != "--port"
            ):
                raise ValueError("Invalid panel startup registration")
            port = int(command[-1])
            if not 1 <= port <= 65535:
                raise ValueError("Invalid panel startup port")
            return port
        return self._legacy_port()

    def _legacy_port(self) -> int:
        ports: set[int] = set()
        for path in self.disabled.path.parent.glob("*"):
            match = re.fullmatch(
                r"(?:workspace|server|backend)-([0-9]+)\.(?:json|log)", path.name
            )
            if match is None:
                continue
            port = int(match[1])
            if not 1 <= port <= 65535:
                raise ValueError("Invalid previous panel port")
            ports.add(port)
        if len(ports) > 1:
            raise ValueError(
                "Multiple previous panel origins found; select a port in the installer"
            )
        return next(iter(ports), 8765)
