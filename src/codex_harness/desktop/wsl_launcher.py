import getpass
import hashlib
import stat
from pathlib import Path

from codex_harness.desktop.windows_subsystem import WindowsSubsystem

from .desktop_launcher import DesktopLauncher


class WslLauncher(DesktopLauncher):
    HOST = WindowsSubsystem
    LEGACY = DesktopLauncher

    def __init__(self, port: int) -> None:
        self.host = self.HOST()
        self.identity = hashlib.sha256(
            (self.host.distribution + getpass.getuser()).encode()
        ).hexdigest()[:12]
        log = self.host.info["local"] + "\\codex-harness\\wsl-" + self.identity
        self.output = log + ".out.log"
        self.errors = log + ".err.log"
        self.input = log + ".stdin"
        self.input_file = self.FILE(self.host.local / f"wsl-{self.identity}.stdin")
        super().__init__(port, startup=True)
        self.receipt = self.FILE(self.directory / "wsl-startup.json")
        self.activation = self.ASSETS(self.host.activation_command(self._paths[2]))
        self.shortcut = self.ASSETS(
            [
                self.host.info["powershell"],
                "-NoProfile",
                "-NonInteractive",
                "-WindowStyle",
                "Hidden",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                log + ".ps1",
            ]
        )
        self.legacy = self.LEGACY(port, startup=True)

    def install(self) -> Path:
        target = super().install()
        if self.legacy.receipt.path.exists() and self.legacy.status()["installed"]:
            self.legacy.uninstall()
        return target

    def _destinations(self) -> tuple[Path, ...]:
        return (
            self.host.startup / f"Codex Harness WSL {self.identity}.lnk",
            self.host.local / f"wsl-{self.identity}.ico",
            self.directory / "wsl-startup.sh",
            self.host.local / f"wsl-{self.identity}.ps1",
        )

    def _prepare(self, command: list[str], staged: tuple[Path, ...]) -> None:
        if not self.input_file.path.exists():
            self.input_file.write_bytes(b"", exclusive=True)
        state = self.input_file.path.lstat()
        if not stat.S_ISREG(state.st_mode) or state.st_size:
            raise ValueError("The WSL activation input must be an empty regular file")
        shell = self.ASSETS([command[0], "-I", *command[1:]])
        staged[2].write_text(shell.shell_launcher(Path.home()), encoding="utf-8")
        staged[3].write_text(
            self.activation.windows_background_script(
                self.input, self.output, self.errors
            ),
            encoding="utf-8-sig",
        )
        staged[1].write_bytes(
            self.shortcut.windows_icon((self._static / "icon-192.png").read_bytes())
        )
        script = self.shortcut.windows_shortcut(
            Path(self.host.windows_path(staged[0])),
            Path(self.host.windows_path(self._paths[1])),
        )
        self.host.run_encoded(script)
