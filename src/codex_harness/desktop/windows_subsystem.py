import base64
import getpass
import json
import os
import shutil
import subprocess
from pathlib import Path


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

    def linux_path(self, path: str) -> Path:
        result = subprocess.run(
            ["wslpath", "-u", path],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        return Path(result.stdout.strip())
