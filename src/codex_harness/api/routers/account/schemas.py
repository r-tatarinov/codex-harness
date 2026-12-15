from pydantic import Field

from ...project_schema import ExplicitConsent
from ..agent.schemas import Input


class ResetChoice(Input):
    creditId: str | None = Field(min_length=1, max_length=512)


class ResetConfirmation(Input):
    id: str = Field(min_length=36, max_length=36)
    confirmed: ExplicitConsent
