from pydantic import Field

from codex_harness.api.routers.agent.agent_input import AgentInput


class Attachment(AgentInput):
    name: str = Field(max_length=255)
    value: str = Field(max_length=900000)
