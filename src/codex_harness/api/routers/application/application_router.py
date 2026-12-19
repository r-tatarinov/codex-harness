from litestar import Controller, get
from litestar.di import NamedDependency

from codex_harness.api.panel_control import PanelControl
from codex_harness.desktop.panel_status import PanelStatus


class ApplicationRouter(Controller):
    path = "/application"

    @get(sync_to_thread=False)
    def get(self, panel: NamedDependency[PanelControl]) -> PanelStatus:
        return panel.status()
