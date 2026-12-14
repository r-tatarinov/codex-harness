from litestar import Controller

from .... import __version__
from ...access import BrowserSession
from ...workspace import Workspace
from .schemas import SessionInfo


class SessionBaseRouter(Controller):
    def get_session(self, browser: BrowserSession, space: Workspace) -> SessionInfo:
        return SessionInfo(
            version=__version__, mode=browser.mode, project_id=space.current.ref.id
        )
