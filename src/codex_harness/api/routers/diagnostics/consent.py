from pydantic import BaseModel, ConfigDict

from codex_harness.workspace.project_schema import ExplicitConsent


class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    allow_execution: ExplicitConsent
