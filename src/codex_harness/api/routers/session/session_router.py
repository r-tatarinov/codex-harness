from litestar import Response, get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.api.browser_session import BrowserSession
from codex_harness.workspace.workspace import Workspace

from .login import Login
from .session_base_router import SessionBaseRouter
from .session_info import SessionInfo


class SessionRouter(SessionBaseRouter):
    path = "/session"

    @get(sync_to_thread=False)
    def get(
        self,
        browser: NamedDependency[BrowserSession],
        space: NamedDependency[Workspace],
    ) -> Response[SessionInfo]:
        response = Response(content=self.get_session(browser, space), status_code=200)
        browser.renew(response)
        return response

    @post(status_code=200, sync_to_thread=False)
    def post(
        self,
        data: JSONBody[Login],
        browser: NamedDependency[BrowserSession],
        space: NamedDependency[Workspace],
    ) -> Response[SessionInfo]:
        response = Response(content=self.get_session(browser, space), status_code=200)
        browser.login(data.token, response)
        return response
