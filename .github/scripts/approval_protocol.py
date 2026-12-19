from codex_harness.agent.conversations.app_server import AppServer


class ApprovalProtocol(AppServer):
    def __init__(self) -> None:
        super().__init__(lambda message: None)
        self.sent: list[dict] = []

    def send(self, message: dict) -> None:
        self.sent.append(message)
