import asyncio
import hashlib
import json
import shutil
import subprocess
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit

import tomlkit
from pydantic import TypeAdapter

from .codex_configuration import CodexConfiguration
from .mcp_document import McpDocument
from .mcp_schema import McpEdit, McpOverride, McpTarget, McpValues
from .permissions import Permissions
from .protocol import AppServer
from .schema import Conversation


class Mcp:
    DOCUMENT = McpDocument
    OVERRIDES = TypeAdapter(list[McpOverride])
    POLICY_FIELDS = frozenset(
        {
            "enabled",
            "default_tools_enabled",
            "default_tools_approval_mode",
            "enabled_tools",
            "disabled_tools",
            "tools",
        }
    )

    def __init__(
        self,
        server: AppServer,
        directory: Path,
        configuration: CodexConfiguration,
        permissions: Permissions,
    ) -> None:
        self.server = server
        self.directory = directory / "mcp"
        self.configuration = configuration
        self.permissions = permissions

    async def read(self, root: Path | None, chat: Conversation | None) -> dict:
        current, document, previous, revision = await self._snapshot(root, chat)
        config = current["config"]
        overrides = self._overrides(previous) if chat else []
        local = (
            [item.target for item in overrides]
            if chat
            else document.targets(tomlkit.parse(previous).unwrap())
        )
        targets = document.targets(config)
        targets.extend(target for target in local if target not in targets)
        servers = []
        for target in targets:
            settings = deepcopy(document.entry(config, target))
            for item in overrides:
                if item.target == target:
                    document.patch(settings, item.values.model_dump(exclude_unset=True))
            servers.append(
                {
                    "name": target.name,
                    "target": target.model_dump(),
                    "local": target in local,
                    **document.public(settings),
                }
            )
        policy = (
            (await self.permissions.runtime(chat)).thread.get("approvalPolicy")
            if chat
            else config.get("approval_policy")
        )
        return {
            "servers": servers,
            "revision": revision,
            "runtime": chat.mcp if chat else {},
            "approval_policy": policy,
        }

    async def preview(
        self, root: Path | None, chat: Conversation | None, change: McpEdit
    ) -> dict:
        current, document, previous, revision = await self._snapshot(root, chat)
        await self._validate(
            current["config"], document, change, scoped=chat is not None, chat=chat
        )
        proposed = self._render(document, previous, chat, change)
        diff = (
            json.dumps(
                {
                    "target": change.target.model_dump(),
                    "changed_fields": sorted(change.values.model_fields_set),
                    "action": change.action,
                },
                indent=2,
            )
            if chat
            else document.diff(previous, proposed, change.target)
        )
        return {"revision": revision, "diff": diff}

    async def apply(
        self,
        root: Path | None,
        chat: Conversation | None,
        change: McpEdit,
        revision: str,
    ) -> dict:
        async with self.configuration.lock:
            current, document, previous, expected = await self._snapshot(root, chat)
            if expected != revision:
                raise ValueError("MCP settings changed. Refresh the preview.")
            await self._validate(
                current["config"], document, change, scoped=chat is not None, chat=chat
            )
            proposed = self._render(document, previous, chat, change)
            if chat:
                if (
                    proposed.strip() != previous.strip()
                    and chat.loaded
                    and (not chat.rollout or not chat.rollout.is_file())
                ):
                    raise ValueError(
                        "Choose MCP settings before creating the chat, or apply this change after its first turn"
                    )
                self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                await asyncio.to_thread(
                    self.configuration.write, document, previous, proposed
                )
            else:
                version = next(
                    (
                        layer["version"]
                        for layer in current.get("layers") or []
                        if layer["name"].get("file") == str(document.path)
                    ),
                    None,
                )
                await self.configuration.apply(
                    document, root, previous, proposed, version
                )
        return await self.read(root, chat)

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

    def overrides(self, chat: Conversation) -> tuple[dict, str]:
        document = self.DOCUMENT(self.directory / f"{chat.id}.json")
        raw = document.read()
        return self._parameters(document, self._overrides(raw)), (
            hashlib.sha256(raw.encode()).hexdigest() if raw else ""
        )

    async def initial(self, root: Path, values: list[McpOverride]) -> dict:
        current, document, _, _ = await self._snapshot(root, None)
        for item in values:
            await self._validate(
                current["config"],
                document,
                McpEdit(target=item.target, values=item.values),
                scoped=True,
            )
        return self._parameters(document, values)

    def save_initial(self, chat: Conversation, values: list[McpOverride]) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        document = self.DOCUMENT(self.directory / f"{chat.id}.json")
        text = self.OVERRIDES.dump_json(values, exclude_unset=True).decode() + "\n"
        self.configuration.write(document, "", text)
        chat.mcp_revision = hashlib.sha256(text.encode()).hexdigest()

    def forget(self, chat: Conversation) -> None:
        document = self.DOCUMENT(self.directory / f"{chat.id}.json")
        document.read()
        document.path.unlink(missing_ok=True)
        document.path.with_suffix(".json.bak").unlink(missing_ok=True)

    def _tool(self, tool: dict) -> dict:
        result = {
            key: tool[key]
            for key in ("name", "description", "inputSchema", "annotations")
            if key in tool
        }
        meta = tool.get("_meta") or {}
        result["connectorId"] = meta.get("connector_id") or meta.get("connectorId")
        return result

    async def _registered(self, chat: Conversation | None, name: str) -> None:
        catalog = await self.catalog(chat, name)
        if not any(item["name"] == name for item in catalog["servers"]):
            raise ValueError("Select a configured MCP server")

    async def _snapshot(
        self, root: Path | None, chat: Conversation | None
    ) -> tuple[dict, McpDocument, str, str]:
        await self.server.connect()
        current = await self.server.call(
            "config/read", cwd=str(root) if root else None, includeLayers=True
        )
        path = self.server.home / "config.toml"
        if root is not None:
            path = root / ".codex/config.toml"
        if chat is not None:
            path = self.directory / f"{chat.id}.json"
        document = self.DOCUMENT(path)
        previous = await asyncio.to_thread(document.read)
        revision = hashlib.sha256(
            json.dumps([str(path), previous, current], sort_keys=True).encode()
        ).hexdigest()
        return current, document, previous, revision

    def _overrides(self, text: str) -> list[McpOverride]:
        values = self.OVERRIDES.validate_json(text or "[]")
        for item in values:
            self._policy_values(item.target, item.values)
        return values

    def _parameters(self, document: McpDocument, values: list[McpOverride]) -> dict:
        result: dict = {}
        for item in values:
            document.patch(
                result,
                document.overrides(
                    item.values.model_dump(exclude_unset=True), item.target.path
                ),
            )
        return result

    def _render(
        self,
        document: McpDocument,
        previous: str,
        chat: Conversation | None,
        change: McpEdit,
    ) -> str:
        target, values, action = change.target, change.values, change.action
        if chat is None:
            return document.render(previous, target, values, action)
        entries = self._overrides(previous)
        current = next(
            (
                item.values.model_dump(exclude_unset=True)
                for item in entries
                if item.target == target
            ),
            {},
        )
        entries = [item for item in entries if item.target != target]
        if action == "upsert":
            document.patch(current, values.model_dump(exclude_unset=True))
            if current:
                entries.append(
                    McpOverride(target=target, values=McpValues.model_validate(current))
                )
        return self.OVERRIDES.dump_json(entries, exclude_unset=True).decode() + "\n"

    async def _validate(
        self,
        config: dict,
        document: McpDocument,
        change: McpEdit,
        *,
        scoped: bool = False,
        chat: Conversation | None = None,
    ) -> None:
        target, values, action = change.target, change.values, change.action
        if scoped or target.kind != "server":
            self._policy_values(target, values)
        configured = document.entry(config, target)
        if target.kind == "server":
            if scoped and not configured:
                raise ValueError("Select a configured MCP server")
            effective = configured | values.model_dump(exclude_unset=True)
            if action == "upsert" and not (
                effective.get("command") or effective.get("url")
            ):
                raise ValueError("Configure a stdio command or an HTTP URL")
            return
        if configured or (target.kind == "app" and target.name == "_default"):
            return
        catalog = await self.catalog(chat)
        found = any(
            (
                (item.get("pluginId") == target.owner and item["name"] == target.name)
                if target.kind == "plugin"
                else any(
                    tool.get("connectorId") == target.name
                    for tool in item["tools"].values()
                )
            )
            for item in catalog["servers"]
        )
        if not found:
            raise ValueError(
                "Select an installed plugin server or connected app from Codex"
            )

    def _policy_values(self, target: McpTarget, values: McpValues) -> None:
        if not values.model_fields_set <= self.POLICY_FIELDS:
            raise ValueError(
                "Connection details can only be edited for ordinary servers in global or workspace settings"
            )
        if target.kind == "app" and values.model_fields_set & {
            "enabled_tools",
            "disabled_tools",
        }:
            raise ValueError(
                "Configure app tools through their individual enabled policy"
            )
        if target.kind != "app" and "default_tools_enabled" in values.model_fields_set:
            raise ValueError("default_tools_enabled is an app setting")
        for tool in (values.tools or {}).values():
            allowed = {"approval_mode"}
            if target.kind == "app":
                allowed.update({"enabled", "approvals_reviewer"})
            if target.kind == "server":
                allowed.add("output_token_limit")
            if not tool.model_fields_set <= allowed:
                raise ValueError(
                    "This tool policy is not supported for the selected source"
                )
