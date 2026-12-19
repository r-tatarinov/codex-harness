from litestar import Controller, get, post
from litestar.di import NamedDependency
from litestar.exceptions import PermissionDeniedException
from litestar.params import JSONBody

from codex_harness.agent.account.account import Account
from codex_harness.agent.account.account_info import AccountInfo
from codex_harness.agent.account.account_usage import AccountUsage
from codex_harness.agent.account.reset_preview import ResetPreview
from codex_harness.agent.account.reset_result import ResetResult
from codex_harness.agent.conversations.agent import Agent
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.workspace import Workspace

from .reset_choice import ResetChoice
from .reset_confirmation import ResetConfirmation


class AccountRouter(Controller):
    path = "/account"

    @get()
    async def read(
        self, agent: NamedDependency[Agent], project: NamedDependency[ProjectContext]
    ) -> AccountInfo:
        return await self._billing(agent, project).read()

    @get("/usage")
    async def usage(
        self, agent: NamedDependency[Agent], project: NamedDependency[ProjectContext]
    ) -> AccountUsage | None:
        return await self._billing(agent, project).usage()

    @post("/reset/preview", status_code=200)
    async def preview(
        self,
        agent: NamedDependency[Agent],
        locked: NamedDependency[Workspace],
        data: JSONBody[ResetChoice],
    ) -> ResetPreview:
        return await self._billing(agent, locked.current).review(data.creditId)

    @post("/reset/confirm", status_code=200)
    async def confirm(
        self,
        agent: NamedDependency[Agent],
        locked: NamedDependency[Workspace],
        data: JSONBody[ResetConfirmation],
    ) -> ResetResult:
        return await self._billing(agent, locked.current).confirm(data.id)

    @staticmethod
    def _billing(agent: Agent, project: ProjectContext) -> Account:
        if not project.global_scope:
            raise PermissionDeniedException(detail="Open the global workspace")
        return agent.account
