from pydantic import Field

from codex_harness.api.routers.agent.agent_input import AgentInput
from codex_harness.workspace.project_schema import ExplicitConsent


class ResetConfirmation(AgentInput):
    id: str = Field(min_length=36, max_length=36)
    confirmed: ExplicitConsent
