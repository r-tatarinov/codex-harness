import re
from dataclasses import dataclass
from typing import TypedDict

WINDOWS_BACKGROUND_FLAGS = 0x00000008 | 0x00000200
WINDOWS_NO_WINDOW = 0x08000000
WINDOWS_POWERSHELL = "System32/WindowsPowerShell/v1.0/powershell.exe"


@dataclass(frozen=True)
class ActivationState:
    identity: str
    version: str
    pid: int

    def __post_init__(self) -> None:
        if not isinstance(self.identity, str) or not re.fullmatch(
            r"[a-zA-Z0-9_-]{43}", self.identity
        ):
            raise ValueError("Invalid panel activation identity")
        if not isinstance(self.version, str) or not self.version:
            raise ValueError("Invalid panel activation version")
        if type(self.pid) is not int or self.pid < 1:
            raise ValueError("Invalid panel activation process")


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
