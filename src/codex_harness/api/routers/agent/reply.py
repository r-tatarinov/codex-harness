from pydantic import Field

from codex_harness.api.routers.agent.schemas import Answers
from codex_harness.api.routers.agent.thread_request import ThreadRequest


class Reply(ThreadRequest):
    key: str
    accept: bool
    answers: Answers = Field(default_factory=dict)
    decision: str | None = Field(default=None, max_length=32)
