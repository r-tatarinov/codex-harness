from pydantic import AliasPath, BaseModel, Field

from codex_harness.agent.account.account_profile import AccountProfile
from codex_harness.agent.account.limits import Limits
from codex_harness.agent.account.resets import Resets


class AccountInfo(BaseModel, strict=True):
    userId: str | None = Field(default=None, exclude=True)
    workspace_id: str | None = Field(
        default=None,
        exclude=True,
        validation_alias=AliasPath("workspaceRouting", "chatgptAccountId"),
    )
    account: AccountProfile | None = None
    limits: Limits | None = None
    verified: bool = False

    @property
    def identity(self) -> tuple[str | None, str | None]:
        account_id = self.limits.accountId if self.limits else None
        return self.userId, self.workspace_id or account_id

    @property
    def resets(self) -> Resets | None:
        return self.limits.rateLimitResetCredits if self.limits else None
