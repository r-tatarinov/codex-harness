from typing import Annotated

from pydantic import Field

from codex_harness.api.routers.agent.attachment import Attachment
from codex_harness.api.routers.agent.thread_request import ThreadRequest


class Steering(ThreadRequest):
    apps: list[Annotated[str, Field(min_length=1, max_length=256)]] = Field(
        default_factory=list, max_length=8
    )
    skills: list[Annotated[str, Field(min_length=1, max_length=4096)]] = Field(
        default_factory=list, max_length=8
    )
    turn: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=150000)
    files: list[Attachment] = Field(default_factory=list, max_length=8)
    client_id: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")
