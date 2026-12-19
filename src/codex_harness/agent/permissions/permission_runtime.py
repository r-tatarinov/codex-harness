from dataclasses import dataclass


@dataclass
class PermissionRuntime:
    thread: dict
    turn: dict
    revision: str
