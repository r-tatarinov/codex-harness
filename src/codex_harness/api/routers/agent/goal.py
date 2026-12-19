from pydantic import Field

from codex_harness.api.routers.agent.thread_request import ThreadRequest


class Goal(ThreadRequest):
    objective: str | None = Field(default=None, max_length=8000)
    budget: int | None = Field(default=None, ge=1)
