from pydantic import BaseModel, ConfigDict, Field


class ProjectSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern="^(global|[0-9a-f]{64})$")
