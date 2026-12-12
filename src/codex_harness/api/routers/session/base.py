from litestar import Controller

from ...access import BrowserSession
from ...workspace import Workspace
from .schemas import SessionInfo


class SessionBaseRouter(Controller):
    def get_session(self, browser: BrowserSession, space: Workspace) -> SessionInfo:
        return SessionInfo(mode=browser.mode, project_id=space.current.ref.id)
