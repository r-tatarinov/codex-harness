from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody

from codex_harness.agent.conversations.agent import Agent
from codex_harness.workspace.project_context import ProjectContext

from .goal import Goal
from .prompt import Prompt
from .question_reply import QuestionReply
from .steering import Steering
from .thread_request import ThreadRequest


class TurnsRouter(Controller):
    path = "/turns"

    @post("/start", status_code=202)
    async def start(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Prompt],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.start(
            chat,
            data.text,
            data.model,
            data.effort,
            data.mode,
            [(f.name, f.value) for f in data.files],
            data.plan,
            manual=data.manual,
            speed=data.speed,
            client_id=data.client_id,
            skills=data.skills,
            apps=data.apps,
        )

    @post("/steer", status_code=200)
    async def steer(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Steering],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        return await agent.steer(
            chat,
            data.turn,
            data.text,
            [(f.name, f.value) for f in data.files],
            client_id=data.client_id,
            skills=data.skills,
            apps=data.apps,
        )

    @post("/answer", status_code=200)
    async def answer(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[QuestionReply],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        await agent.answer(
            chat,
            data.item,
            data.turn,
            data.answers,
            data.model,
            data.effort,
            data.mode,
            data.manual,
            speed=data.speed,
        )
        return {}

    @post("/stop", status_code=200)
    async def stop(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ThreadRequest],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        await agent.stop(chat)
        return {}

    @post("/goal", status_code=200)
    async def goal(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[Goal],
    ) -> dict:
        chat = await agent.thread(project, data.thread)
        if data.objective is None:
            return await agent.server.call("thread/goal/get", threadId=chat.id)
        return await agent.goal(chat, data.objective, data.budget)
