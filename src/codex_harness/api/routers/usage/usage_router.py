from litestar import Controller, post
from litestar.di import NamedDependency
from litestar.params import JSONBody
from litestar.response import Stream

from codex_harness.agent.conversations.agent import Agent
from codex_harness.workspace.project_context import ProjectContext

from .report_request import ReportRequest


class UsageRouter(Controller):
    @post("/usage/report", status_code=200)
    async def report(
        self,
        agent: NamedDependency[Agent],
        project: NamedDependency[ProjectContext],
        data: JSONBody[ReportRequest],
    ) -> Stream:
        return Stream(
            agent.usage.report(project, data.include_unknown),
            media_type="application/x-ndjson",
        )
