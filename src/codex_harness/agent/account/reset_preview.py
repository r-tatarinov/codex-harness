from pydantic import BaseModel, ConfigDict, Field

from codex_harness.agent.account.account_info import AccountInfo
from codex_harness.agent.account.reset_credit import ResetCredit


class ResetPreview(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    account: AccountInfo
    credit: ResetCredit | None
    expires: float = Field(exclude=True)
