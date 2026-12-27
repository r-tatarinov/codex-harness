import sys

from codex_harness import __version__
from codex_harness.installation.shared_toolchain import SharedToolchain

from .codex_runtime import CodexRuntime
from .panel_client import PanelClient


class DesktopSetup:
    CODEX_RUNTIME = CodexRuntime
    PANEL_CLIENT = PanelClient
    SHARED_TOOLCHAIN = SharedToolchain

    def __init__(self, port: int | None = None) -> None:
        self.client = self.PANEL_CLIENT(port)
        self.startup = self.client.startup
        self.tools = self.SHARED_TOOLCHAIN()

    def plan(self, *, frontend: bool) -> dict[str, object]:
        codex = self.CODEX_RUNTIME()
        return {
            "version": __version__,
            "python": sys.executable,
            "codex": codex.description,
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
        self.client.restart_listener()
        print("Checking activation with the backend stopped", flush=True)
        self.client.verify_activation()
        print(
            f"Ready: open the existing PWA icon or http://127.0.0.1:{self.startup.port}/",
            flush=True,
        )
