import argparse
import sys
import time
from typing import TYPE_CHECKING, Literal

from codex_harness.desktop.activation_listener import ActivationListener
from codex_harness.desktop.desktop_launcher import DesktopLauncher
from codex_harness.desktop.panel_browser import PanelBrowser
from codex_harness.desktop.panel_client import PanelClient

if TYPE_CHECKING or "ui" in sys.argv or "--pwa" in sys.argv:
    try:
        from codex_harness.api.panel_server import PanelServer

        server_type: type[PanelServer] | None = PanelServer
    except ModuleNotFoundError:
        server_type = None
else:
    server_type = None


class PanelCommand:
    SERVER = server_type
    PANEL_BROWSER = PanelBrowser
    PANEL_CLIENT = PanelClient
    LISTENER = ActivationListener
    LAUNCHER = DesktopLauncher

    def __init__(self, arguments: argparse.Namespace) -> None:
        self.arguments = arguments
        self.client = self.PANEL_CLIENT(arguments.port)
        self.browser = self.PANEL_BROWSER()

    def run(self) -> int:
        if self.arguments.command == "ui" and (
            self.arguments.stop
            or self.arguments.uninstall_app
            or self.arguments.disable_autostart
        ):
            return self.run_panel_action()
        if getattr(self.arguments, "activation_listener", False):
            listener = self.LISTENER(self.client.port)
            listener.run()
            return 0
        if self.SERVER is None:
            raise RuntimeError(
                'Install the optional UI with python -m pip install "codex-harness[pwa]"'
            )
        mode: Literal["init", "ui", "global"] = (
            "global"
            if getattr(self.arguments, "global_scope", False)
            else self.arguments.command
        )
        if self.arguments.command == "ui" and (
            self.arguments.install_app
            or self.arguments.background
            or self.arguments.enable_autostart
        ):
            return self.run_panel_action()
        if not getattr(self.arguments, "background_child", False):
            return self.run_foreground_panel(mode)
        try:
            panel = self.SERVER(self.arguments.cwd, mode, self.client.port)
            return panel.launch(
                no_browser=self.arguments.no_browser,
                background_child=True,
            )
        except KeyboardInterrupt:
            return 0

    def run_foreground_panel(self, mode: str) -> int:
        self._open(mode, app_window=False)
        print(
            f"Codex Harness · http://127.0.0.1:{self.client.port}/ · Ctrl+C to stop",
            flush=True,
        )
        try:
            while self.client.connection.record.path.exists():
                time.sleep(0.5)
        except KeyboardInterrupt:
            self.client.stop()
        return 0

    def run_panel_action(self) -> int:
        if self.arguments.enable_autostart or self.arguments.disable_autostart:
            self.client.startup.set_enabled(self.arguments.enable_autostart)
            print(
                "Panel activation enabled"
                if self.arguments.enable_autostart
                else "Panel activation disabled"
            )
            return 0
        if self.arguments.install_app or self.arguments.uninstall_app:
            launcher = self.LAUNCHER(self.client.port)
            path = (
                launcher.uninstall()
                if self.arguments.uninstall_app
                else launcher.install()
            )
            print(f"Desktop launcher: {path}")
            return 0
        if self.arguments.stop:
            self.client.stop()
            print("Panel stopped. Codex hooks remain active.")
            return 0
        self._open("ui", app_window=True)
        return 0

    def _open(self, mode: str, *, app_window: bool) -> None:
        url = self.client.start(self.arguments.cwd, mode=mode)
        if self.arguments.no_browser or not self.browser.open(
            url, app_window=app_window
        ):
            print(f"Open this private link in a local browser: {url}", flush=True)
