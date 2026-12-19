from pydantic import BaseModel


class Credits(BaseModel, strict=True):
    hasCredits: bool
    unlimited: bool
    balance: str | None = None
