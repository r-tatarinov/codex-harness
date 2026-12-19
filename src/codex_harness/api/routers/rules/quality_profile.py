from pydantic import BaseModel


class QualityProfile(BaseModel):
    id: str
    default: bool
    rules: dict[str, int]
    limits: dict[str, int]
