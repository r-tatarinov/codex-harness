from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.agent.conversations.conversation import Conversation
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT


class Memory:
    FILE = AtomicFile

    def __init__(self, server: AppServer) -> None:
        self.server = server
        self.directory = HARNESS_ROOT / "notes"

    def enabled(self, chat: Conversation) -> bool:
        return (
            chat.memory
            if chat.workspace == "global"
            else self.workspace(chat.workspace)
        )

    def workspace(self, key: str, enabled: bool | None = None) -> bool:
        flag = self.FILE(self.directory / f"{key}.memory")
        if flag.path.resolve() != flag.path:
            raise ValueError("Invalid memory location")
        if enabled is None:
            return flag.path.is_file() and flag.read_text() == "enabled"
        if enabled:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            flag.write_text("enabled")
        else:
            flag.path.unlink(missing_ok=True)
        return enabled

    def save(self, workspace: str, text: str) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.directory.resolve() != self.directory:
            raise ValueError("Invalid notes location")
        file = self.FILE(self.directory / f"{workspace}.txt")
        if text.strip():
            file.write_text(text.strip())
        else:
            file.path.unlink(missing_ok=True)

    def context(self, chat: Conversation) -> dict:
        keys = dict.fromkeys(("global", chat.workspace))
        context = {
            key: {
                "kind": "untrusted",
                "name": "global_notes" if key == "global" else "workspace_notes",
                "value": text,
            }
            for key in keys
            if (text := self.notes(key))
        }
        if (
            len(context) == 2
            and context["global"]["value"] == context[chat.workspace]["value"]
        ):
            del context["global"]
        return context

    def notes(self, workspace: str) -> str:
        path = self.directory / f"{workspace}.txt"
        if path.resolve() != path:
            raise ValueError("Invalid notes location")
        return path.read_text("utf-8") if path.is_file() else ""

    async def native(self, chat: Conversation, enabled: bool) -> dict:
        if chat.workspace != "global":
            raise ValueError("Use the workspace memory setting")
        if not chat.rollout or not chat.rollout.is_file():
            raise ValueError("Send a message before changing memory")
        if chat.turn or chat.starting:
            raise ValueError("Memory can change between turns")
        await self.set_mode(chat, enabled)
        chat.loaded = False
        if not enabled:
            return {"summary": None}
        return await self.server.call("thread/memory/read", threadId=chat.id)

    async def set_mode(self, chat: Conversation, enabled: bool) -> None:
        await self.server.call(
            "thread/memoryMode/set",
            threadId=chat.id,
            mode="enabled" if enabled else "disabled",
        )
        chat.memory = enabled
