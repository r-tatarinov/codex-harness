from typing import TypedDict


class PanelStatus(TypedDict):
    version: str
    port: int
    identity: str
    stopping: bool
