from pydantic import BaseModel


class Spending(BaseModel, strict=True):
    limit: str
    used: str
    remainingPercent: int
    resetsAt: int
    unit: str = "credit"
