import asyncio
from urllib.parse import urlencode

from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.api.browser_session import BrowserSession
from codex_harness.desktop.panel_browser import PanelBrowser
from codex_harness.workspace.project_context import ProjectContext

from .app_window import AppWindow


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
                agent.threads.workspace_root, project, data.workspace
            )
        address, fragment = browser.launch_url().split("#", 1)
        query = urlencode({"workspace": data.workspace, "thread": data.thread})
        url = f"{address}?{query}#{fragment}"
        if not await asyncio.to_thread(panel_browser.open_app, url):
            raise ValueError(
                "Install Chrome, Chromium or Microsoft Edge to open an app window"
            )
        return {"opened": True}
