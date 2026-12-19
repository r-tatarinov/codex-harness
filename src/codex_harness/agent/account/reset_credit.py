from pydantic import BaseModel


class ResetCredit(BaseModel, strict=True):
    id: str
    status: str
    resetType: str
    title: str | None = None
    description: str | None = None
    expiresAt: int | None = None
