from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from ...agent.service import Agent
from ...context import ProjectContext
from .schemas import SkillChoice, SkillScope


class SkillsRouter(Controller):
    path = "/skills"

    @post("/list", status_code=200)
    async def list(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[SkillScope],
    ) -> dict:
        root, _ = await agent.scope(project, data.workspace, data.thread)
        return await agent.skills.catalog(root, refresh=data.refresh)

    @post("/configure", status_code=200)
    async def configure(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[SkillChoice],
    ) -> dict:
        root, _ = await agent.scope(project, data.workspace, data.thread)
        return await agent.skills.configure(root, data.path, data.enabled)
