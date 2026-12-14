import sys

from . import __version__
from .startup import PanelStartup
from .toolchain import SharedToolchain
from .ui_client import PanelClient


class DesktopSetup:
    def __init__(self, port: int | None = None) -> None:
        self.startup = PanelStartup(port)
        self.tools = SharedToolchain()

    def plan(self, *, frontend: bool) -> dict[str, object]:
        return {
            "version": __version__,
            "python": sys.executable,
            "port": self.startup.port,
            "activation_enabled": self.startup.enabled,
            "startup": str(self.startup.launcher.target),
            "frontend": self.tools.plan() if frontend else None,
            "preserved": "Project files, Codex hooks, policies, instruction files and the existing browser PWA icon",
        }

    def apply(self, *, frontend: bool) -> None:
        if frontend:
            print("Installing and verifying shared frontend tools", flush=True)
            self.tools.install()
        if not self.startup.enabled:
            print("Panel activation remains disabled by the user", flush=True)
            return
        print("Registering panel activation", flush=True)
        self.startup.configure()
        client = PanelClient(self.startup.port)
        client.restart_listener()
        print("Checking activation with the backend stopped", flush=True)
        client.verify_activation()
        print(
            f"Ready: open the existing PWA icon or http://127.0.0.1:{self.startup.port}/",
            flush=True,
        )
