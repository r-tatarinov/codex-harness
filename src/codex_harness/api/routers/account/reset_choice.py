from pydantic import Field

from codex_harness.api.routers.agent.agent_input import AgentInput


class ResetChoice(AgentInput):
    creditId: str | None = Field(min_length=1, max_length=512)
