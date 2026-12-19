from typing import Literal

from pydantic import Field

from codex_harness.api.routers.agent.thread_request import ThreadRequest


class ThreadChange(ThreadRequest):
    action: Literal["rename", "archive", "restore", "delete"]
    title: str = Field(default="", max_length=240)
    confirmed: bool = False
