from litestar import Controller, get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.desktop.panel_startup import PanelStartup
from codex_harness.workspace.workspace import Workspace

from .startup_action import StartupAction


class StartupRouter(Controller):
    path = "/application/startup"

    @get(sync_to_thread=True)
    def get(self, startup: NamedDependency[PanelStartup]) -> dict[str, bool]:
        return {"enabled": startup.enabled}

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[StartupAction],
        startup: NamedDependency[PanelStartup],
        locked: NamedDependency[Workspace],
    ) -> dict[str, bool]:
        if not data.confirmed:
            raise ValueError("Confirm panel activation changes")
        startup.set_enabled(data.enabled)
        return {"enabled": startup.enabled}
