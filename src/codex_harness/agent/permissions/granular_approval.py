from pydantic import BaseModel, ConfigDict

from codex_harness.agent.permissions.prompt_categories import PromptCategories


class GranularApproval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    granular: PromptCategories
