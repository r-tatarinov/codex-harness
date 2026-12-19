from typing import Literal

from pydantic import BaseModel


class ResetResult(BaseModel, strict=True):
    outcome: Literal["reset", "alreadyRedeemed", "nothingToReset", "noCredit"]
