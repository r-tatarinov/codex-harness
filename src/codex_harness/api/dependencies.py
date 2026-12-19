from collections.abc import Iterator

from litestar import Request
from litestar.datastructures import State
from litestar.di import NamedDependency
from litestar.exceptions import HTTPException

from codex_harness.agent.conversations.agent import Agent
from codex_harness.api.routers.rules.rule_catalog import RuleCatalog
from codex_harness.desktop.desktop_launcher import DesktopLauncher
from codex_harness.desktop.panel_browser import PanelBrowser
from codex_harness.desktop.panel_startup import PanelStartup
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.workspace import Workspace

from .browser_session import BrowserSession
from .panel_control import PanelControl


def agent(state: State) -> Agent:
    return state.agent


def browser_session(state: State) -> BrowserSession:
    return state.session


def panel_control(state: State) -> PanelControl:
    return state.panel


def desktop_launcher(panel: NamedDependency[PanelControl]) -> DesktopLauncher:
    return DesktopLauncher(panel.instance.port)


def panel_startup(panel: NamedDependency[PanelControl]) -> PanelStartup:
    return PanelStartup(panel.instance.port)


def panel_browser() -> PanelBrowser:
    return PanelBrowser()


def workspace(state: State) -> Workspace:
    return state.workspace


def catalog(state: State) -> RuleCatalog:
    return state.catalog


def current(request: Request, space: NamedDependency[Workspace]) -> ProjectContext:
    project = space.current
    if request.headers.getall("x-project", []) != [project.ref.id]:
        raise HTTPException(
            status_code=409, detail="Active workspace changed. Reload the interface."
        )
    return project


def exclusive(
    project: NamedDependency[ProjectContext],
    space: NamedDependency[Workspace],
    panel: NamedDependency[PanelControl],
) -> Iterator[Workspace]:
    with space.idle():
        if panel.stopping:
            raise HTTPException(status_code=409, detail="Panel is stopping")
        if space.current is not project:
            raise HTTPException(
                status_code=409,
                detail="Active workspace changed. Reload the interface.",
            )
        yield space
