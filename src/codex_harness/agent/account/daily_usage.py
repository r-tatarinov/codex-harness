from datetime import date

from pydantic import BaseModel, Field


class DailyUsage(BaseModel, strict=True):
    startDate: date = Field(strict=False)
    tokens: int = Field(ge=0)
