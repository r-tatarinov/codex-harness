from typing import Literal

from pydantic import Field

from ..agent.schemas import HistoryPage, Thread


class Changes(HistoryPage):
    mode: Literal["turn", "session", "tree"]
    turn: str | None = None


class FileView(Thread):
    path: str = Field(min_length=1, max_length=4096)
    tree: bool = False


class Quality(Thread):
    turn: str = Field(pattern="^[a-zA-Z0-9_-]{1,128}$")
