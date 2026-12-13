from litestar import Controller

from ....installation_schema import HookStatus
from ...context import ProjectContext


class HooksBaseRouter(Controller):
    def get_hooks(self, project: ProjectContext) -> tuple[HookStatus, ...]:
        if project.global_scope:
            return project.setup.global_hooks.inspect(project.setup.global_settings())
        settings = project.setup.settings()
        return project.hooks.inspect(settings)
