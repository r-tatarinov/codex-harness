from codex_harness.api.routers.agent.agent_input import AgentInput


class Monitor(AgentInput):
    thread: str | None = None
    workspace: str | None = None
