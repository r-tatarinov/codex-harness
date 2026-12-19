from pydantic import BaseModel, Field

from codex_harness.agent.account.reset_credit import ResetCredit


class Resets(BaseModel, strict=True):
    availableCount: int = Field(ge=0)
    credits: list[ResetCredit] | None = None
