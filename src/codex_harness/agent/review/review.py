import asyncio
from pathlib import Path

from codex_harness.agent.conversations.conversation import Conversation
from codex_harness.agent.history.turn_history import TurnHistory
from codex_harness.agent.review.working_tree import WorkingTree
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.hooks.retries.retry_store import RetryStore


class Review:
    RETRY_STORE = RetryStore
    WORKING_TREE = WorkingTree
    FILE = AtomicFile

    def __init__(self, turns: TurnHistory) -> None:
        self.turns = turns
        self.retries = self.RETRY_STORE(HARNESS_ROOT / "state", {})

    async def changes(
        self, chat: Conversation, mode: str, cursor: str | None, turn_id: str | None
    ) -> dict:
        tree = self.WORKING_TREE(chat.root)
        if mode == "tree":
            return {"files": await asyncio.to_thread(tree.summary), "cursor": None}
        turns, next_cursor, _ = await self.turns.page(
            chat, cursor, review=mode, turn=turn_id if mode == "turn" else None
        )
        files = []
        for turn in turns:
            for item in turn["items"]:
                if item["type"] != "fileChange" or item["status"] != "completed":
                    continue
                files.extend(tree.patches(turn["id"], item["changes"]))
        chat.previews.update(item["path"] for item in files)
        return {
            "files": files,
            "cursor": next_cursor,
        }

    def findings(self, chat: Conversation, turn: str) -> dict:
        scope = self.retries.scope(
            {"session_id": chat.id, "cwd": str(chat.root), "turn_id": turn}
        )
        reports = [
            scope.path / name
            for name in ("project-results.json", "file-results.json")
            if (scope.path / name).is_file()
        ]
        reports.sort(key=lambda path: path.lstat().st_mtime_ns, reverse=True)
        for path in [*reports, scope.path / "request.json"]:
            name = path.name
            file = self.FILE(path)
            if not file.path.is_file() or file.path.resolve() != file.path:
                continue
            data = file.read_json()
            findings = data.get("items", data.get("findings", []))
            items = findings[:5000]
            for item in items:
                location = Path(item["path"])
                if location.is_relative_to(chat.root):
                    item["path"] = str(location.relative_to(chat.root))
            return {
                "items": items,
                "total": data.get("total", len(findings)),
                "source": name,
                "analyzer": data.get("analyzer"),
                "status": data.get("status"),
            }
        return {"items": [], "total": 0, "source": None}
