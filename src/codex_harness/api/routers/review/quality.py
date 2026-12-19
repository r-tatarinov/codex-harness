from pydantic import Field

from codex_harness.api.routers.agent.thread_request import ThreadRequest


class Quality(ThreadRequest):
    turn: str = Field(pattern="^[a-zA-Z0-9_-]{1,128}$")
