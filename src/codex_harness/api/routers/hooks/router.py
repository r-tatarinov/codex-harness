from litestar import get
from litestar.di import NamedDependency

from ....installation_schema import HookStatus
from ...context import ProjectContext
from .base import HooksBaseRouter


class HooksRouter(HooksBaseRouter):
    path = "/hooks"

    @get(sync_to_thread=True)
    def get(self, project: NamedDependency[ProjectContext]) -> tuple[HookStatus, ...]:
        return self.get_hooks(project)
