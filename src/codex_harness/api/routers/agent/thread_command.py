from typing import Literal

from pydantic import Field

from .thread_request import ThreadRequest


class ThreadCommand(ThreadRequest):
    action: Literal["compact", "fork", "review"]
    instructions: str = Field(default="", max_length=4000)
