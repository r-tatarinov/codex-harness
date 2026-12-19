from litestar import Controller

from codex_harness.installation.hook_registration_status import HookRegistrationStatus
from codex_harness.workspace.project_context import ProjectContext


class HooksBaseRouter(Controller):
    def get_hooks(self, project: ProjectContext) -> tuple[HookRegistrationStatus, ...]:
        if project.global_scope:
            return project.setup.global_hooks.inspect(project.setup.global_settings())
        settings = project.setup.settings()
        return project.hooks.inspect(settings)
