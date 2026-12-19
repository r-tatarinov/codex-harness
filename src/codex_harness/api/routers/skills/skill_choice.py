from pydantic import Field

from codex_harness.api.routers.skills.skill_scope import SkillScope
from codex_harness.workspace.project_schema import ExplicitConsent


class SkillChoice(SkillScope):
    path: str = Field(min_length=1, max_length=4096)
    enabled: bool
    confirmed: ExplicitConsent
