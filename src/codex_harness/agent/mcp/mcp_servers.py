import asyncio
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.agent.conversations.conversation import Conversation


class McpServers:
    def __init__(self, server: AppServer) -> None:
        self.server = server

    async def reload(self, chat: Conversation | None) -> dict:
        if chat and (chat.turn or chat.starting):
            raise ValueError("MCP changes apply after the active turn finishes")
        await self.server.call("config/mcpServer/reload")
        return {"queued": True}

    async def login(self, chat: Conversation | None, name: str) -> dict:
        await self._registered(chat, name)
        result = await self.server.call(
            "mcpServer/oauth/login", name=name, threadId=chat.id if chat else None
        )
        if urlsplit(result["authorizationUrl"]).scheme not in {"http", "https"}:
            raise ValueError("Codex returned an unsupported authorization URL")
        return {key: result.get(key) for key in ("authorizationUrl", "loginId")}

    async def logout(
        self, root: Path | None, chat: Conversation | None, name: str
    ) -> dict:
        await self._registered(chat, name)
        executable = shutil.which("codex")
        if executable is None:
            raise RuntimeError("Codex CLI not found")
        result = await asyncio.to_thread(
            subprocess.run,
            [executable, "mcp", "logout", "--", name],
            cwd=root or Path.home(),
            capture_output=True,
            timeout=30,
            check=False,
        )
        if result.returncode:
            raise RuntimeError("Codex could not sign out this MCP server")
        return {"signed_out": True}

    async def _registered(self, chat: Conversation | None, name: str) -> None:
        catalog = await self.catalog(chat, name)
        if not any(item["name"] == name for item in catalog["servers"]):
            raise ValueError("Select a configured MCP server")

    async def catalog(
        self, chat: Conversation | None, server: str | None = None
    ) -> dict:
        await self.server.connect()
        cursor = None
        entries = []
        while True:
            page = await self.server.call(
                "mcpServerStatus/list",
                threadId=chat.id if chat else None,
                serverName=server,
                cursor=cursor,
                limit=30,
                detail="toolsAndAuthOnly",
            )
            for entry in page["data"]:
                result = {
                    key: entry.get(key)
                    for key in (
                        "name",
                        "pluginId",
                        "environmentId",
                        "httpOrigin",
                        "authStatus",
                        "runtimeStatus",
                        "toolsError",
                    )
                }
                result["tools"] = {
                    key: self._tool(tool) for key, tool in entry["tools"].items()
                }
                entries.append(result)
            cursor = page.get("nextCursor")
            if not cursor:
                return {"servers": entries}

    def _tool(self, tool: dict) -> dict:
        result = {
            key: tool[key]
            for key in ("name", "description", "inputSchema", "annotations")
            if key in tool
        }
        meta = tool.get("_meta") or {}
        result["connectorId"] = meta.get("connector_id") or meta.get("connectorId")
        return result
