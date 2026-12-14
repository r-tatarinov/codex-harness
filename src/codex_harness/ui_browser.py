import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path


class PanelBrowser:
    def open(self, url: str, *, app_window: bool = False) -> bool:
        try:
            if app_window:
                command = self._app_command(url)
                if command:
                    subprocess.Popen(
                        command,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=os.name != "nt",
                    )
                    return True
            return webbrowser.open(url)
        except (OSError, webbrowser.Error):
            return False

    def _app_command(self, url: str) -> list[str]:
        for binary in (
            "chromium",
            "chromium-browser",
            "google-chrome",
            "google-chrome-stable",
            "msedge",
            "microsoft-edge",
        ):
            found = shutil.which(binary)
            if found:
                return [found, f"--app={url}"]
        if sys.platform == "darwin":
            for name in ("Google Chrome", "Microsoft Edge", "Chromium"):
                if (Path("/Applications") / f"{name}.app").is_dir():
                    return ["/usr/bin/open", "-a", name, "--args", f"--app={url}"]
        if os.name == "nt":
            return self._windows_command(url)
        return []

    def _windows_command(self, url: str) -> list[str]:
        for variable in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
            base = os.environ.get(variable)
            if not base:
                continue
            for relative in (
                "Google/Chrome/Application/chrome.exe",
                "Microsoft/Edge/Application/msedge.exe",
            ):
                binary = Path(base) / relative
                if binary.is_file():
                    return [str(binary), f"--app={url}"]
        return []
