from typing import Literal

from codex_harness.api.routers.agent.thread_request import ThreadRequest


class HistoryPage(ThreadRequest):
    cursor: str | None = None
    direction: Literal["asc", "desc"] = "desc"
