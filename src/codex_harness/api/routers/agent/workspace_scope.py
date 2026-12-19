from pydantic import Field

from codex_harness.api.routers.agent.agent_input import AgentInput


class WorkspaceScope(AgentInput):
    workspace: str = Field(pattern="^(global|[0-9a-f]{64})$")
