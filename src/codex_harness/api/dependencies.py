from collections.abc import Iterator

from litestar import Request
from litestar.datastructures import State
from litestar.di import NamedDependency
from litestar.exceptions import HTTPException

from .access import BrowserSession
from .context import ProjectContext
from .routers.rules.catalog import RuleCatalog
from .workspace import Workspace


def browser_session(state: State) -> BrowserSession:
    return state.session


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
) -> Iterator[Workspace]:
    if not space.changes.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another operation is in progress")
    try:
        if space.current is not project:
            raise HTTPException(
                status_code=409,
                detail="Active workspace changed. Reload the interface.",
            )
        if project.operation.status == "running":
            raise HTTPException(
                status_code=409, detail="An installation is in progress"
            )
        yield space
    finally:
        space.changes.release()
