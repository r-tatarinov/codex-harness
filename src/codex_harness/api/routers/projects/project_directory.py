from pydantic import BaseModel, Field

from codex_harness.workspace.project_schema import ExplicitConsent


class ProjectDirectory(BaseModel, strict=True, extra="forbid"):
    path: str = Field(min_length=1, max_length=4096, pattern=r"^[^\x00-\x1f]+$")
    confirmed: ExplicitConsent
