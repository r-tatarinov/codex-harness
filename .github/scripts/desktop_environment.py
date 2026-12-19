import os
import subprocess
import time
from pathlib import Path


class DesktopEnvironment:
    def __init__(self, root: Path, python: Path, timeout: int) -> None:
        self.home = root / "home with spaces"
        self.home.mkdir()
        self.python = python
        self.timeout = timeout
        self.ui = self.home / ".codex/harness/ui"
        self.command = [
            str(python),
            "-I",
            "-c",
            "from codex_harness.cli import main; raise SystemExit(main())",
        ]
        self.env = os.environ | {
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "CODEX_HOME": str(self.home / ".codex"),
            "XDG_DATA_HOME": str(self.home / "share"),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "APPDATA": str(self.home / "Roaming"),
            "LOCALAPPDATA": str(self.home / "Local"),
            "PATH": str(python.parent) + os.pathsep + os.environ["PATH"],
            "HARNESS_PYTHON": str(python),
        }

    def cli(self, *arguments: str) -> str:
        return self.run([*self.command, *arguments]).stdout

    def cleanup(self, port: int) -> None:
        for action in ("--disable-autostart", "--stop"):
            self.run([*self.command, "ui", action, "--port", str(port)], check=False)
        activation = self.ui / f"activation-{port}.json"
        deadline = time.monotonic() + 15
        while activation.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        assert not activation.exists()

    def run(
        self, arguments: list[str], *, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            arguments,
            cwd=self.home,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=self.timeout,
            check=False,
        )
        if check and result.returncode:
            raise AssertionError(
                (
                    arguments,
                    result.returncode,
                    result.stdout[-16000:],
                    result.stderr[-16000:],
                )
            )
        return result

    def logs(self) -> None:
        for log in self.ui.glob("*.log"):
            print(log.name, log.read_text(errors="replace")[-16000:])
