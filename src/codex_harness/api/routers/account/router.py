from litestar import Controller, get, post
from litestar.di import NamedDependency
from litestar.exceptions import PermissionDeniedException
from litestar.params import JSONBody

from ...agent.account import Account
from ...agent.account_schema import AccountInfo, AccountUsage, ResetPreview, ResetResult
from ...agent.service import Agent
from ...context import ProjectContext
from ...workspace import Workspace
from .schemas import ResetChoice, ResetConfirmation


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
