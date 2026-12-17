import asyncio
from pathlib import Path
from urllib.parse import urlencode

from litestar import Controller, Request, Response, get, post
from litestar.background_tasks import BackgroundTask
from litestar.di import NamedDependency
from litestar.exceptions import HTTPException, PermissionDeniedException
from litestar.params import JSONBody

from ....desktop import DesktopLauncher
from ....startup import PanelStartup
from ....ui_browser import PanelBrowser
from ....ui_schema import LauncherStatus, PanelStatus
from ...access import BrowserSession
from ...agent.service import Agent
from ...context import ProjectContext
from ...panel_control import PanelControl
from ...workspace import Workspace
from .schemas import (
    ApplicationAction,
    AppWindow,
    LauncherAction,
    OpenApplication,
    StartupAction,
)


class ApplicationRouter(Controller):
    path = "/application"

    @get(sync_to_thread=False)
    def get(self, panel: NamedDependency[PanelControl]) -> PanelStatus:
        return panel.status()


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


class AppWindowRouter(Controller):
    path = "/application/window"

    @post(status_code=200)
    async def post(
        self,
        data: JSONBody[AppWindow],
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        browser: NamedDependency[BrowserSession],
        panel_browser: NamedDependency[PanelBrowser],
    ) -> dict[str, bool]:
        if data.thread:
            chat = await agent.thread(project, data.thread)
            if chat.workspace != data.workspace:
                raise ValueError("Chat belongs to a different workspace")
        else:
            await asyncio.to_thread(
                agent.history.workspace_root, project, data.workspace
            )
        address, fragment = browser.launch_url().split("#", 1)
        query = urlencode({"workspace": data.workspace, "thread": data.thread})
        url = f"{address}?{query}#{fragment}"
        if not await asyncio.to_thread(panel_browser.open_app, url):
            raise ValueError(
                "Install Chrome, Chromium or Microsoft Edge to open an app window"
            )
        return {"opened": True}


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
