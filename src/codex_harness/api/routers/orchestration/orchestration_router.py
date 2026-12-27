import asyncio

from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.orchestration.model_choice import ModelChoice
from codex_harness.workspace.project_context import ProjectContext

from .profile_change import ProfileChange
from .profile_query import ProfileQuery


class OrchestrationRouter(Controller):
    path = "/orchestration"

    @post("/read", status_code=200)
    async def read(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ProfileQuery],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        route = await agent.orchestration.read(
            data.workspace, root, data.thread, data.preview
        )
        result = route.view(ModelChoice(chat.model, chat.effort) if chat else None)
        if data.preview is None and not data.thread:
            await agent.catalog.load()
            result["models"] = list(agent.catalog.models.values())
        return result

    @post("/apply", status_code=200)
    async def apply(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ProfileChange],
    ) -> dict:
        root, chat = await agent.scope(project, data.workspace, data.thread)
        if chat and chat.starting:
            raise ValueError("Wait for the current turn to start")
        if data.profiles:
            await agent.catalog.load()
        selection = await asyncio.to_thread(
            agent.orchestration.store.save,
            data.workspace,
            data.thread,
            data.revision,
            data.choice,
            data.profiles,
            agent.catalog.models,
        )
        route = await agent.orchestration.resolve(selection, root)
        return route.view(ModelChoice(chat.model, chat.effort) if chat else None)
