import asyncio
from collections.abc import Callable

from codex_harness.agent.conversations.app_server import AppServer


class ChatProtocol(AppServer):
    def __init__(self, notify: Callable[[dict], None]) -> None:
        super().__init__(notify)
        self.calls: list[tuple[str, dict]] = []
        self.config: dict = {}

    async def connect(self) -> None:
        return

    async def call(self, method: str, **params: object) -> dict:
        self.calls.append((method, params))
        await asyncio.sleep(0)
        if method == "config/read":
            return {"config": self.config, "origins": {}, "layers": []}
        if method == "thread/read":
            return {"thread": {"id": params["threadId"], "path": None}}
        if method == "turn/steer":
            return {"turnId": params["expectedTurnId"]}
        if method == "turn/start":
            turn = {"id": "turn-" + str(params["threadId"]), "status": "inProgress"}
            self.notify(
                {
                    "method": "turn/started",
                    "params": {"threadId": params["threadId"], "turn": turn},
                }
            )
            return {"turn": turn}
        raise AssertionError(method)
