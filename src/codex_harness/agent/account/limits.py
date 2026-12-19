from pydantic import BaseModel, Field

from codex_harness.agent.account.meter import Meter
from codex_harness.agent.account.resets import Resets


class Limits(BaseModel, strict=True):
    accountId: str | None = Field(default=None, exclude=True)
    rateLimits: Meter
    rateLimitsByLimitId: dict[str, Meter] | None = None
    rateLimitResetCredits: Resets | None = None
    ordinaryUsageAllowed: bool | None = None
