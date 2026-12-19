import time
from uuid import uuid4

from pydantic import ValidationError

from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.checks.file_lock import FileLock

from .account_info import AccountInfo
from .account_usage import AccountUsage
from .limits import Limits
from .reset_credit import ResetCredit
from .reset_preview import ResetPreview
from .reset_result import ResetResult


class Account:
    def __init__(self, server: AppServer, lock: FileLock) -> None:
        self.server = server
        self.lock = lock
        self.preview: ResetPreview | None = None
        self.last_attempt: ResetPreview | None = None

    async def usage(self) -> AccountUsage | None:
        await self.server.connect()
        try:
            result = await self.server.call("account/usage/read")
            return AccountUsage.model_validate(result)
        except (RuntimeError, ValidationError):
            return None

    async def review(self, credit_id: str | None) -> ResetPreview:
        self.preview = None
        info = await self.read()
        credit = self._eligible(info, credit_id)
        if (
            self.last_attempt
            and self.last_attempt.account.identity == info.identity
            and self.last_attempt.account.resets == info.resets
        ):
            raise ValueError("Check the previous reset in Codex before retrying")
        self.preview = ResetPreview(
            id=str(uuid4()), account=info, credit=credit, expires=time.monotonic() + 120
        )
        return self.preview

    async def confirm(self, key: str) -> ResetResult:
        plan = self.preview
        if plan is None or plan.id != key:
            raise ValueError("Review the current reset before confirming")
        with self.lock.held(blocking=False):
            info = await self.read()
            if self.preview is not plan:
                raise ValueError("Review the current reset before confirming")
            self.preview = None
            if info != plan.account or time.monotonic() >= plan.expires:
                raise ValueError("Account or limits changed. Review the reset again")
            params = {"idempotencyKey": key}
            if plan.credit is not None:
                params["creditId"] = plan.credit.id
            self._eligible(info, params.get("creditId"))
            self.last_attempt = plan
            try:
                reply = await self.server.call(
                    "account/rateLimitResetCredit/consume", **params
                )
                result = ResetResult.model_validate(reply)
            except (RuntimeError, OSError, ValidationError) as exc:
                raise RuntimeError(
                    "Reset outcome unknown. Check your limits in Codex."
                ) from exc
            if result.outcome not in {"reset", "alreadyRedeemed"}:
                self.last_attempt = None
            return result

    async def read(self, *, details: bool = True) -> AccountInfo:
        await self.server.connect()
        raw = await self.server.call("account/read", refreshToken=False)
        info = AccountInfo.model_validate(raw | {"limits": None, "verified": False})
        if info.account is None or info.account.type != "chatgpt":
            return info
        try:
            limits = await self.server.call(
                "account/rateLimits/read", excludeResetCreditDetails=not details
            )
            snapshot = Limits.model_validate(limits)
            if not (
                info.workspace_id
                and snapshot.accountId
                and info.workspace_id != snapshot.accountId
            ):
                info.limits = snapshot
                info.verified = bool(info.userId and snapshot.accountId)
        except (RuntimeError, ValidationError):
            if details:
                self.preview = None
        return info

    @staticmethod
    def _eligible(info: AccountInfo, credit_id: str | None) -> ResetCredit | None:
        resets = info.resets
        if not info.verified or not resets or not resets.availableCount:
            raise ValueError("No verified reset available")
        if credit_id is None and resets.credits is None:
            return None
        for credit in resets.credits or []:
            if (
                credit.id == credit_id
                and credit.status == "available"
                and credit.resetType == "codexRateLimits"
                and (credit.expiresAt is None or credit.expiresAt > time.time())
            ):
                return credit
        raise ValueError("Select an available, unexpired reset")
