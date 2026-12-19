from typing import Literal

from codex_harness.api.routers.agent.history_page import HistoryPage


class Changes(HistoryPage):
    mode: Literal["turn", "session", "tree"]
    turn: str | None = None
