from pathlib import Path

from litestar import Controller, Request, post
from litestar.di import NamedDependency
from litestar.exceptions import PermissionDeniedException
from litestar.params import JSONBody

from codex_harness.api.panel_control import PanelControl
from codex_harness.workspace.workspace import Workspace

from .open_application import OpenApplication


class OpenApplicationRouter(Controller):
    path = "/application/open"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        request: Request,
        data: JSONBody[OpenApplication],
        panel: NamedDependency[PanelControl],
        space: NamedDependency[Workspace],
    ) -> dict[str, str]:
        if not panel.authorized(request.headers):
            raise PermissionDeniedException(
                detail="Open projects through the local launcher"
            )
        root = Path(data.cwd) if data.cwd is not None else None
        return {"url": panel.open(space, root, data.mode)}
