from pydantic import Field

from codex_harness.api.routers.agent.agent_input import AgentInput


class ThreadRequest(AgentInput):
    thread: str = Field(pattern="^[a-zA-Z0-9_-]{1,128}$")
