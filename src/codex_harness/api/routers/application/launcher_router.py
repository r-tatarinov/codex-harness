from litestar import Controller, get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.desktop.desktop_launcher import DesktopLauncher
from codex_harness.desktop.launcher_status import LauncherStatus
from codex_harness.workspace.workspace import Workspace

from .launcher_action import LauncherAction


class LauncherRouter(Controller):
    path = "/application/launcher"

    @get(sync_to_thread=True)
    def get(self, launcher: NamedDependency[DesktopLauncher]) -> LauncherStatus:
        return launcher.status()

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[LauncherAction],
        launcher: NamedDependency[DesktopLauncher],
        locked: NamedDependency[Workspace],
    ) -> LauncherStatus:
        if not data.confirmed:
            raise ValueError("Confirm desktop launcher changes")
        if data.action == "install":
            launcher.install()
        else:
            launcher.uninstall()
        return launcher.status()
