from litestar import post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.api.routers.rules.rule_catalog import RuleCatalog
from codex_harness.workspace.draft import Draft
from codex_harness.workspace.preview import Preview
from codex_harness.workspace.tool_environment import ToolEnvironment
from codex_harness.workspace.workspace import Workspace

from .installation_base_router import InstallationBaseRouter


class InstallationPreviewRouter(InstallationBaseRouter):
    path = "/installation/preview"

    @post(status_code=200, sync_to_thread=True)
    def post(
        self,
        data: JSONBody[Draft],
        locked: NamedDependency[Workspace],
        catalog: NamedDependency[RuleCatalog],
        tools: NamedDependency[ToolEnvironment],
    ) -> Preview:
        return self.preview_installation(locked.current, catalog, tools, data)
