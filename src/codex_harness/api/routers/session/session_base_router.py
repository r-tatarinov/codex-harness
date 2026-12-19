from litestar import Controller

from codex_harness import __version__
from codex_harness.api.browser_session import BrowserSession
from codex_harness.workspace.workspace import Workspace

from .session_info import SessionInfo


class SessionBaseRouter(Controller):
    def get_session(self, browser: BrowserSession, space: Workspace) -> SessionInfo:
        return SessionInfo(
            version=__version__, mode=browser.mode, project_id=space.current.ref.id
        )
