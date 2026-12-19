from pydantic import Field

from codex_harness.api.routers.agent.thread_request import ThreadRequest


class ItemOutput(ThreadRequest):
    turn: str
    item: str
    page: int = Field(ge=0)
