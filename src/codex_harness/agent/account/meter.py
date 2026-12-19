from pydantic import BaseModel

from codex_harness.agent.account.credits import Credits
from codex_harness.agent.account.limit_window import LimitWindow
from codex_harness.agent.account.spending import Spending


class Meter(BaseModel, strict=True):
    limitId: str | None = None
    limitName: str | None = None
    normalModelSlug: str | None = None
    primary: LimitWindow | None = None
    secondary: LimitWindow | None = None
    credits: Credits | None = None
    individualLimit: Spending | None = None
    spendControlReached: bool | None = None
    rateLimitReachedType: str | None = None
