from typing import TypedDict


class FileState(TypedDict):
    exists: bool
    content: str | None
