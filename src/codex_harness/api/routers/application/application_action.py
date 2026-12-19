from pydantic import BaseModel, ConfigDict


class ApplicationAction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    confirmed: bool
