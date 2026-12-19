from pydantic import BaseModel, ConfigDict


class PromptCategories(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    sandbox_approval: bool
    rules: bool
    mcp_elicitations: bool
    request_permissions: bool = False
    skill_approval: bool = False
