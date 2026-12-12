from pydantic import BaseModel, ConfigDict, Field

from ...project_schema import ExplicitConsent


class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    allow_execution: ExplicitConsent


class FileSelection(Consent):
    files: list[str] = Field(min_length=1, max_length=50)
