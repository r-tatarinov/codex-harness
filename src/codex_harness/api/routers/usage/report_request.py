from codex_harness.api.routers.agent.agent_input import AgentInput


class ReportRequest(AgentInput):
    include_unknown: bool = False
