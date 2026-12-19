import re
from dataclasses import dataclass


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
