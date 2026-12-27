import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path

from .ui_schema import WINDOWS_NO_WINDOW, WINDOWS_POWERSHELL


class CodexRuntime:
    def __init__(self) -> None:
        self.executable = self._path_executable()
        self.source: str | None = None
        if self.executable:
            self.source = "Codex CLI"
            return
        for path in self._bundled_executables():
            if os.access(path, os.X_OK) and path.is_file():
                self.source = "Codex Desktop"
                self.executable = str(path)
                return

    @property
    def description(self) -> str:
        if self.executable:
            return f"{self.source} ({self.executable})"
        return "No Codex executable found. Chat needs Codex Desktop with a bundled CLI or codex on PATH."

    def _bundled_executables(self) -> Iterator[Path]:
        binary = "codex.exe" if sys.platform == "win32" else "codex"
        for resources in self._resources():
            yield resources / "codex-cli" / "bin" / binary
            yield resources / binary
            if sys.platform == "darwin":
                yield resources / "codex-cli/CodexCLI.app/Contents/MacOS/codex"
        if sys.platform == "win32":
            yield from self._windows_copies()

    def _resources(self) -> Iterator[Path]:
        if sys.platform == "darwin":
            for folder in (Path.home() / "Applications", Path("/Applications")):
                for name in ("Codex.app", "ChatGPT.app"):
                    yield folder / name / "Contents" / "Resources"
        elif sys.platform == "win32":
            yield from self._windows_resources()
        elif sys.platform == "linux":
            for root in (Path.home() / ".local/lib", Path("/usr/lib"), Path("/opt")):
                for name in ("codex", "chatgpt", "Codex", "ChatGPT"):
                    yield root / name / "resources"

    def _windows_resources(self) -> Iterator[Path]:
        if package := self._windows_package():
            yield package / "app" / "resources"
        local = Path(os.environ.get("LOCALAPPDATA", ""))
        for directory in (local / "Programs", Path(os.environ.get("ProgramFiles", ""))):
            if directory.is_absolute():
                yield directory / "Codex/resources"
                yield directory / "ChatGPT/resources"

    def _windows_package(self) -> Path | None:
        system = Path(os.environ.get("SystemRoot", ""))
        if not system.is_absolute():
            return None
        try:
            result = subprocess.run(
                [
                    str(system / WINDOWS_POWERSHELL),
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    (
                        "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); "
                        "Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1 -ExpandProperty InstallLocation"
                    ),
                ],
                cwd=system,
                capture_output=True,
                creationflags=WINDOWS_NO_WINDOW,
                check=True,
                encoding="utf-8-sig",
                timeout=4,
            )
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return None
        location = Path(result.stdout.strip())
        return location if location.is_absolute() else None

    @staticmethod
    def _path_executable() -> str | None:
        search = os.pathsep.join(
            path for path in os.get_exec_path() if os.path.isabs(path)
        )
        executable = shutil.which("codex", path=search)
        if executable and os.path.isabs(executable):
            return executable
        return None

    @staticmethod
    def _windows_copies() -> Iterator[Path]:
        directory = Path(os.environ.get("LOCALAPPDATA", "")) / "OpenAI/Codex/bin"
        if not directory.is_absolute():
            return
        with suppress(OSError):
            copies = [
                path
                for path in directory.glob("*/codex.exe")
                if re.fullmatch("[0-9a-f]{16}", path.parent.name)
            ]
            yield from sorted(copies, key=os.path.getmtime, reverse=True)
