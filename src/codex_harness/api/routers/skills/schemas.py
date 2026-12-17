from pydantic import Field

from ...project_schema import ExplicitConsent
from ..agent.schemas import WorkspaceScope


class SkillScope(WorkspaceScope):
    thread: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")
    refresh: bool = False


class SkillChoice(SkillScope):
    path: str = Field(min_length=1, max_length=4096)
    enabled: bool
    confirmed: ExplicitConsent
