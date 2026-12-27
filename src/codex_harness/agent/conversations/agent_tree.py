from typing import ClassVar


class AgentTree:
    LIMIT = 48
    ACTIVITY: ClassVar = {
        "started": "running",
        "completed": "completed",
        "interrupted": "interrupted",
    }

    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}
        self.turns: dict[str, str] = {}

    def view(self) -> dict:
        return {
            "agents": list(self.nodes.values()),
            "subagentsActive": bool(self.turns),
        }

    def next_turn(self) -> None:
        self.nodes = {key: self.nodes[key] for key in self.turns}

    def disconnect(self) -> None:
        for node in self.nodes.values():
            if node["status"] in {"running", "pendingInit"}:
                node["status"] = "unknown"
        self.turns.clear()

    def register(self, thread: dict) -> bool:
        node = self._node(thread["id"], thread["parentThreadId"])
        if not node:
            return False
        node["role"] = self.role(thread)
        node["name"] = thread.get("agentNickname")
        self._model(node, thread)
        return True

    def event(self, method: str, data: dict) -> bool:
        key = data["threadId"]
        node = self.nodes[key]
        match method:
            case "turn/started":
                self.turns[key] = data["turn"]["id"]
                node["status"] = "running"
                node.pop("duration", None)
                node.pop("result", None)
            case "thread/closed":
                if self.turns.pop(key, None):
                    node["status"] = "interrupted"
            case "turn/completed":
                return self._finish(key, data["turn"])
            case "thread/settings/updated":
                self._model(node, data["threadSettings"])
            case "model/rerouted":
                node["model"] = data["toModel"]
            case "thread/tokenUsage/updated":
                node["tokens"] = data["tokenUsage"]["total"]["totalTokens"]
            case "item/completed":
                item = data["item"]
                if item["type"] == "agentMessage":
                    node["result"] = item["text"][:1000]
                else:
                    return self.observe(key, item)
            case _:
                return False
        return True

    def _finish(self, key: str, turn: dict) -> bool:
        if self.turns.get(key, turn["id"]) != turn["id"]:
            return False
        self.turns.pop(key, None)
        node = self.nodes[key]
        node.update(status=turn["status"], duration=turn.get("durationMs"))
        if turn.get("error"):
            node["result"] = turn["error"]["message"][:1000]
        return True

    def observe(self, parent: str, item: dict) -> bool:
        if item["type"] == "subAgentActivity":
            node = self._node(item["agentThreadId"], parent)
            if not node:
                return False
            node["role"] = item["agentPath"]
            status = self.ACTIVITY.get(item["kind"])
            if status and (
                status == "running"
                or node["status"] not in {"failed", "errored", "interrupted"}
            ):
                node["status"] = status
            self._model(node, item)
            return True
        if item["type"] != "collabAgentToolCall":
            return False
        self._collaboration(parent, item)
        return True

    def _collaboration(self, parent: str, item: dict) -> None:
        states = item["agentsStates"]
        for key in dict.fromkeys([*item["receiverThreadIds"], *states]):
            if key == parent or (
                key not in self.nodes and item["tool"] != "spawnAgent"
            ):
                continue
            node = self._node(key, parent)
            if not node:
                continue
            if item["tool"] == "spawnAgent":
                node["task"] = (item.get("prompt") or "")[:800]
                node["requested"] = item.get("model")
                node["requestedEffort"] = item.get("reasoningEffort")
            if state := states.get(key):
                node["status"] = state["status"]
                if state.get("message"):
                    node["result"] = state["message"][:1000]

    def _node(self, key: str, parent: str) -> dict | None:
        if len(self.nodes) >= self.LIMIT and key not in self.nodes:
            for previous, node in self.nodes.items():
                if previous not in self.turns and node["status"] not in {
                    "pendingInit",
                    "running",
                }:
                    del self.nodes[previous]
                    break
            else:
                return None
        return self.nodes.setdefault(
            key, {"id": key, "parent": parent, "status": "pendingInit"}
        )

    @staticmethod
    def role(thread: dict) -> str:
        source = thread.get("source")
        if isinstance(source, dict):
            subagent = source.get("subAgent")
            if isinstance(subagent, dict):
                path = subagent.get("thread_spawn", {}).get("agent_path")
                if path:
                    return path
        return thread.get("agentRole") or ""

    @staticmethod
    def _model(node: dict, data: dict) -> None:
        if data.get("model"):
            node["model"] = data["model"]
        if effort := data.get("reasoningEffort") or data.get("effort"):
            node["effort"] = effort
