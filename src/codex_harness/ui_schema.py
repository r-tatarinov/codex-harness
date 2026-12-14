import re
from dataclasses import dataclass
from typing import TypedDict

WINDOWS_BACKGROUND_FLAGS = 0x00000008 | 0x00000200


class PanelStatus(TypedDict):
    version: str
    port: int
    identity: str
    stopping: bool


class LauncherStatus(TypedDict):
    installed: bool
    path: str


@dataclass(frozen=True)
class PanelInstance:
    port: int
    identity: str
    token: str

    def __post_init__(self) -> None:
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ValueError("Invalid panel port")
        for value in (self.identity, self.token):
            if not isinstance(value, str) or not re.fullmatch(
                r"[a-zA-Z0-9_-]{43}", value
            ):
                raise ValueError("Invalid panel credentials")

    @property
    def origin(self) -> str:
        return (
            f"http://127.0.0.1:{self.port}" if self.port != 80 else "http://127.0.0.1"
        )
