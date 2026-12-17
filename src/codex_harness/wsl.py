import base64
import getpass
import hashlib
import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

from .desktop import DesktopLauncher


class WindowsSubsystem:
    def __init__(self) -> None:
        executable = shutil.which("powershell.exe")
        if executable is None:
            raise RuntimeError(
                "WSL PWA activation needs Windows interoperability and powershell.exe on PATH"
            )
        self.powershell = executable
        self.distribution = os.environ["WSL_DISTRO_NAME"]
        script = (
            '$browser=@("$env:LOCALAPPDATA\\Google\\Chrome\\Application\\chrome.exe",'
            '"$env:ProgramFiles\\Google\\Chrome\\Application\\chrome.exe",'
            '"$env:ProgramFiles\\Microsoft\\Edge\\Application\\msedge.exe",'
            '"${env:ProgramFiles(x86)}\\Microsoft\\Edge\\Application\\msedge.exe")'
            " | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1; "
            "@{startup=[Environment]::GetFolderPath('Startup');"
            'local=$env:LOCALAPPDATA;powershell="$PSHOME\\powershell.exe";'
            'wsl="$env:SystemRoot\\System32\\wsl.exe";browser=$browser}'
            " | ConvertTo-Json -Compress"
        )
        info = json.loads(
            self.run_encoded(
                base64.b64encode(script.encode("utf-16le")).decode("ascii")
            )
        )
        if not all(
            isinstance(info.get(key), str) and info[key]
            for key in ("startup", "local", "powershell", "wsl")
        ):
            raise ValueError("Invalid Windows environment returned to WSL")
        if info.get("browser") is not None and not isinstance(info["browser"], str):
            raise ValueError("Invalid Windows browser path")
        self.info = info
        self.startup = self.linux_path(info["startup"])
        self.local = self.linux_path(info["local"]) / "codex-harness"

    def run_encoded(self, script: str) -> str:
        prefix = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); "
        script = base64.b64encode(
            prefix.encode("utf-16le") + base64.b64decode(script)
        ).decode("ascii")
        result = subprocess.run(
            [
                self.powershell,
                "-NoProfile",
                "-NonInteractive",
                "-EncodedCommand",
                script,
            ],
            capture_output=True,
            check=True,
            timeout=20,
        )
        return result.stdout.decode("utf-8-sig").strip()

    def linux_path(self, path: str) -> Path:
        result = subprocess.run(
            ["wslpath", "-u", path],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        return Path(result.stdout.strip())

    def windows_path(self, path: Path) -> str:
        result = subprocess.run(
            ["wslpath", "-w", str(path.parent)],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        return result.stdout.strip() + "\\" + path.name

    def activation_command(self, script: Path) -> list[str]:
        shell = shutil.which("bash")
        if shell is None:
            raise RuntimeError(
                "WSL PWA activation requires Bash to load the user environment"
            )
        return [
            self.info["wsl"],
            "--distribution",
            self.distribution,
            "--user",
            getpass.getuser(),
            "--exec",
            shell,
            "-li",
            str(script),
        ]

    def app_command(self, url: str) -> list[str]:
        browser = self.info["browser"]
        if not browser:
            return []
        return [str(self.linux_path(browser)), "--app=" + url]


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
