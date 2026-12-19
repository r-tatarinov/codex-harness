from typing import Literal

from codex_harness.api.routers.agent.thread_request import ThreadRequest


class TurnOptions(ThreadRequest):
    model: str
    effort: str = ""
    mode: Literal["default", "plan"] = "default"
