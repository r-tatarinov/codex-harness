from datetime import date
from typing import Literal

from pydantic import AliasPath, BaseModel, ConfigDict, Field


class Profile(BaseModel, strict=True):
    type: str
    email: str | None = None
    planType: str | None = None
    workspaceName: str | None = None


class Window(BaseModel, strict=True):
    usedPercent: int
    resetsAt: int | None = None
    windowDurationMins: int | None = None


class Credits(BaseModel, strict=True):
    hasCredits: bool
    unlimited: bool
    balance: str | None = None


class Spending(BaseModel, strict=True):
    limit: str
    used: str
    remainingPercent: int
    resetsAt: int
    unit: str = "credit"


class Meter(BaseModel, strict=True):
    limitId: str | None = None
    limitName: str | None = None
    normalModelSlug: str | None = None
    primary: Window | None = None
    secondary: Window | None = None
    credits: Credits | None = None
    individualLimit: Spending | None = None
    spendControlReached: bool | None = None
    rateLimitReachedType: str | None = None


class ResetCredit(BaseModel, strict=True):
    id: str
    status: str
    resetType: str
    title: str | None = None
    description: str | None = None
    expiresAt: int | None = None


class Resets(BaseModel, strict=True):
    availableCount: int = Field(ge=0)
    credits: list[ResetCredit] | None = None


class Limits(BaseModel, strict=True):
    accountId: str | None = Field(default=None, exclude=True)
    rateLimits: Meter
    rateLimitsByLimitId: dict[str, Meter] | None = None
    rateLimitResetCredits: Resets | None = None
    ordinaryUsageAllowed: bool | None = None


class AccountInfo(BaseModel, strict=True):
    userId: str | None = Field(default=None, exclude=True)
    workspace_id: str | None = Field(
        default=None,
        exclude=True,
        validation_alias=AliasPath("workspaceRouting", "chatgptAccountId"),
    )
    account: Profile | None = None
    limits: Limits | None = None
    verified: bool = False

    @property
    def identity(self) -> tuple[str | None, str | None]:
        account_id = self.limits.accountId if self.limits else None
        return self.userId, self.workspace_id or account_id

    @property
    def resets(self) -> Resets | None:
        return self.limits.rateLimitResetCredits if self.limits else None


class DailyUsage(BaseModel, strict=True):
    startDate: date = Field(strict=False)
    tokens: int = Field(ge=0)


class UsageSummary(BaseModel, strict=True):
    lifetimeTokens: int | None = None
    peakDailyTokens: int | None = None
    longestRunningTurnSec: int | None = None
    currentStreakDays: int | None = None
    longestStreakDays: int | None = None


class AccountUsage(BaseModel, strict=True):
    summary: UsageSummary
    dailyUsageBuckets: list[DailyUsage] | None = None


class ResetPreview(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    account: AccountInfo
    credit: ResetCredit | None
    expires: float = Field(exclude=True)


class ResetResult(BaseModel, strict=True):
    outcome: Literal["reset", "alreadyRedeemed", "nothingToReset", "noCredit"]
