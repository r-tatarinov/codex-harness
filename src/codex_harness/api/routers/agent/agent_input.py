from pydantic import BaseModel, ConfigDict


class AgentInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
