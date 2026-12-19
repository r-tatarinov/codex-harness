from pydantic import BaseModel


class LimitWindow(BaseModel, strict=True):
    usedPercent: int
    resetsAt: int | None = None
    windowDurationMins: int | None = None
