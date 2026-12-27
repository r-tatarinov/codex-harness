import json

from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.agent.conversations.conversation import Conversation


class Approvals:
    def __init__(self, server: AppServer) -> None:
        self.server = server

    def respond(
        self,
        chat: Conversation,
        key: str,
        accept: bool,
        answers: dict[str, str],
        decision: str | None = None,
    ) -> None:
        request = chat.requests.get(key)
        if not request:
            raise ValueError("Request already resolved")
        data = request["data"]
        thread = data.get("threadId", chat.id)
        turn = chat.turn if thread == chat.id else chat.agents.turns.get(thread)
        if data.get("turnId") and data["turnId"] != turn:
            raise ValueError("Turn has changed")
        method = request["method"]
        if decision is not None:
            result = next(
                (
                    choice["result"]
                    for choice in self.options(method, data, request["canAccept"])
                    if choice["id"] == decision
                ),
                None,
            )
            if result is None:
                raise ValueError("This approval decision is unavailable")
        else:
            if accept and not request["canAccept"]:
                raise ValueError("General chats cannot grant additional permissions")
            result = self._result(method, data, accept, answers)
            available = data.get("availableDecisions")
            if available is not None and result.get("decision") not in available:
                raise ValueError("This approval decision is unavailable")
        self.server.send({"id": request["id"], "result": result})
        del chat.requests[key]

    def options(self, method: str, data: dict, can_accept: bool) -> list[dict]:
        if method == "item/permissions/requestApproval":
            scopes = ("turn", "session") if can_accept else ()
            return [
                {
                    "id": scope,
                    "label": "approveSession" if scope == "session" else "approveChat",
                    "detail": "",
                    "result": {"permissions": data["permissions"], "scope": scope},
                }
                for scope in scopes
            ] + [
                {
                    "id": "decline",
                    "label": "rejectChat",
                    "detail": "",
                    "result": {"permissions": {}, "scope": "turn"},
                }
            ]
        if method not in (
            "item/commandExecution/requestApproval",
            "item/fileChange/requestApproval",
        ):
            return []
        choices = []
        labels = {
            "accept": "approveChat",
            "acceptForSession": "approveSession",
            "decline": "rejectChat",
            "cancel": "cancelChat",
        }
        for index, value in enumerate(self._decisions(data)):
            if not can_accept and value not in ("decline", "cancel"):
                continue
            if isinstance(value, str):
                label, detail = labels[value], ""
            else:
                label = "rememberApproval"
                network = value.get("applyNetworkPolicyAmendment")
                if network:
                    rule = network["network_policy_amendment"]
                    detail = rule["host"]
                    if rule["action"] == "deny":
                        label = "rememberNetworkDeny"
                else:
                    detail = json.dumps(
                        value["acceptWithExecpolicyAmendment"]["execpolicy_amendment"],
                        ensure_ascii=False,
                    )
            choices.append(
                {
                    "id": str(index),
                    "label": label,
                    "detail": detail,
                    "result": {"decision": value},
                }
            )
        return choices

    def _decisions(self, data: dict) -> list:
        decisions = data.get("availableDecisions")
        if data.get("kind") == "humanCommand":
            allowed = ["accept", "decline", "cancel"]
            return (
                allowed
                if decisions is None
                else [value for value in decisions if value in allowed]
            )
        if decisions is not None:
            return decisions
        decisions = ["accept", "acceptForSession", "decline", "cancel"]
        if data.get("proposedExecpolicyAmendment"):
            decisions.append(
                {
                    "acceptWithExecpolicyAmendment": {
                        "execpolicy_amendment": data["proposedExecpolicyAmendment"]
                    }
                }
            )
        decisions.extend(
            {"applyNetworkPolicyAmendment": {"network_policy_amendment": proposal}}
            for proposal in data.get("proposedNetworkPolicyAmendments") or []
        )
        return decisions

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
