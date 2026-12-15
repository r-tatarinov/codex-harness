from .protocol import AppServer
from .schema import Conversation


class Approvals:
    def __init__(self, server: AppServer) -> None:
        self.server = server

    def respond(
        self, chat: Conversation, key: str, accept: bool, answers: dict[str, str]
    ) -> None:
        request = chat.requests.get(key)
        if not request:
            raise ValueError("Request already resolved")
        data = request["data"]
        if data.get("turnId") and data["turnId"] != chat.turn:
            raise ValueError("Turn has changed")
        method = request["method"]
        if accept and not request["canAccept"]:
            raise ValueError("General chats cannot grant additional permissions")
        result = self._result(method, data, accept, answers)
        self.server.send({"id": request["id"], "result": result})
        del chat.requests[key]

    def _result(
        self, method: str, data: dict, accept: bool, answers: dict[str, str]
    ) -> dict:
        if method == "item/tool/requestUserInput":
            values = {}
            for question in data["questions"]:
                key = question["id"]
                if accept and not answers.get(key, "").strip():
                    raise ValueError("Answer every question")
                values[key] = {"answers": [answers[key]] if accept else []}
            return {"answers": values}
        if method == "item/permissions/requestApproval":
            return {
                "permissions": data["permissions"] if accept else {},
                "scope": "turn",
            }
        if method == "mcpServer/elicitation/request":
            return {
                "action": "accept" if accept else "decline",
                "content": answers if accept else None,
            }
        return {"decision": "accept" if accept else "decline"}
