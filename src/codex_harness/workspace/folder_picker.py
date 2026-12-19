import os
import shutil
import subprocess
import sys
from pathlib import Path

from codex_harness.desktop.ui_schema import WINDOWS_NO_WINDOW, WINDOWS_POWERSHELL


class FolderPicker:
    MAC_DIALOG = """
try
    return POSIX path of (choose folder with prompt "Codex Harness")
on error number -128
    return ""
end try
"""
    WINDOWS_DIALOG = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()
$dialog = [System.Windows.Forms.FolderBrowserDialog]::new()
$dialog.Description = 'Codex Harness'
$dialog.ShowNewFolderButton = $false
if ($dialog.ShowDialog() -eq 'OK') { [Console]::Write($dialog.SelectedPath) }
"""

    def choose(self) -> str | None:
        result = subprocess.run(
            self._command(),
            cwd=Path.home(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
            creationflags=WINDOWS_NO_WINDOW if os.name == "nt" else 0,
            timeout=180,
        )
        if (
            result.returncode == 1
            and not result.stderr
            and sys.platform.startswith("linux")
        ):
            return None
        if result.returncode:
            raise RuntimeError("Cannot open the system folder dialog")
        path = result.stdout.decode("utf-8").removesuffix("\n")
        return str(Path(path)) if path else None

    def _command(self) -> list[str]:
        if os.name == "nt":
            return [
                str(Path(os.environ["SystemRoot"]) / WINDOWS_POWERSHELL),
                "-NoProfile",
                "-STA",
                "-Command",
                self.WINDOWS_DIALOG,
            ]
        if sys.platform == "darwin":
            return ["/usr/bin/osascript", "-e", self.MAC_DIALOG]
        if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"):
            if zenity := shutil.which("zenity", path=os.defpath):
                return [
                    zenity,
                    "--file-selection",
                    "--directory",
                    "--title=Codex Harness",
                ]
            if kdialog := shutil.which("kdialog", path=os.defpath):
                return [kdialog, "--getexistingdirectory", str(Path.home())]
        raise RuntimeError("No desktop folder dialog available")
