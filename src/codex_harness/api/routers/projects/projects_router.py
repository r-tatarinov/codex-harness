from litestar import get, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.workspace.project_ref import ProjectRef
from codex_harness.workspace.workspace import Workspace

from .project_directory import ProjectDirectory
from .projects_base_router import ProjectsBaseRouter


class ProjectsRouter(ProjectsBaseRouter):
    path = "/projects"

    @get(sync_to_thread=True)
    def get(self, space: NamedDependency[Workspace]) -> list[ProjectRef]:
        return space.projects()

    @post(
        "/pick-directory",
        status_code=200,
        sync_to_thread=True,
        opt={"local_only": True},
    )
    def pick_directory(
        self, locked: NamedDependency[Workspace]
    ) -> dict[str, str | None]:
        return {"path": locked.picker.choose()}

    @post("/connect", status_code=200, sync_to_thread=True, opt={"local_only": True})
    def connect(
        self, data: JSONBody[ProjectDirectory], locked: NamedDependency[Workspace]
    ) -> ProjectRef:
        return locked.add_project(data.path)
