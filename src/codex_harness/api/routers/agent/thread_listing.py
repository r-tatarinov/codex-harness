from pydantic import Field

from codex_harness.api.routers.agent.agent_input import AgentInput


class ThreadListing(AgentInput):
    archived: bool = False
    search: str = Field(default="", max_length=256)
    cursor: str | None = None
