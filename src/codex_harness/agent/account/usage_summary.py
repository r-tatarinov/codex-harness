from pydantic import BaseModel


class UsageSummary(BaseModel, strict=True):
    lifetimeTokens: int | None = None
    peakDailyTokens: int | None = None
    longestRunningTurnSec: int | None = None
    currentStreakDays: int | None = None
    longestStreakDays: int | None = None
