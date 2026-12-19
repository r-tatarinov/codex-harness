from pydantic import BaseModel

from codex_harness.agent.account.daily_usage import DailyUsage
from codex_harness.agent.account.usage_summary import UsageSummary


class AccountUsage(BaseModel, strict=True):
    summary: UsageSummary
    dailyUsageBuckets: list[DailyUsage] | None = None
