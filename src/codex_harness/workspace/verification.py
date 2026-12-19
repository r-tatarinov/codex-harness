from pydantic import BaseModel, ConfigDict


class Verification(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    max_attempts: int
