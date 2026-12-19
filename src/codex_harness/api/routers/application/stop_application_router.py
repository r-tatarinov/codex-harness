from litestar import Controller, Response, post
from litestar.background_tasks import BackgroundTask
from litestar.di import NamedDependency
from litestar.exceptions import HTTPException
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.api.panel_control import PanelControl
from codex_harness.workspace.workspace import Workspace

from .application_action import ApplicationAction


class StopApplicationRouter(Controller):
    path = "/application/stop"

    @post(status_code=202, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[ApplicationAction],
        agent: NamedDependency[Agent],
        panel: NamedDependency[PanelControl],
        space: NamedDependency[Workspace],
    ) -> Response[dict[str, str]]:
        if not data.confirmed:
            raise ValueError("Confirm stopping the panel")
        if agent.busy:
            raise HTTPException(
                status_code=409,
                detail="Stop active Codex tasks before stopping the panel",
            )
        panel.stop(space)
        return Response(
            content={"status": "stopped"},
            status_code=202,
            background=BackgroundTask(panel.finish_stop),
        )
