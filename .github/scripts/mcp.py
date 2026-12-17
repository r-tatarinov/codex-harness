import asyncio
import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from codex_harness.checks.projects.policy import ProjectPolicy

from codex_harness.api.agent.codex_configuration import CodexConfiguration
from codex_harness.api.agent.mcp import Mcp
from codex_harness.api.agent.mcp_schema import (
    McpEdit,
    McpOverride,
    McpTarget,
    McpValues,
)
from codex_harness.api.agent.permissions import Permissions
from codex_harness.api.agent.protocol import AppServer
from codex_harness.api.agent.schema import Conversation


class McpSmoke:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.home = directory / "codex"
        self.home.mkdir()
        self.root = directory / "project"
        (self.root / ".git").mkdir(parents=True)
        self.config = self.home / "config.toml"
        self.config.write_text(
            f'approval_policy = "on-request"\n# Preserve instructions\n[projects.{json.dumps(str(self.root))}]\ntrust_level="trusted"\n'
        )
        self.server = AppServer(lambda message: None)
        self.writer = CodexConfiguration(
            self.server, directory / "panel", directory / "harness"
        )
        self.permissions = Permissions(
            self.server, directory / "panel", configuration=self.writer
        )
        self.mcp = Mcp(self.server, directory / "panel", self.writer, self.permissions)
        self.target = McpTarget(name="fixture")

    async def run(self) -> None:
        original = os.environ.get("CODEX_HOME")
        os.environ["CODEX_HOME"] = str(self.home)
        try:
            await self.server.connect()
            await self.configuration()
            await self.connections()
            await self.chat_overrides()
            await self.project_settings()
            await self.conflicts()
            await self.authorization()
        finally:
            await self.server.close()
            if original is None:
                os.environ.pop("CODEX_HOME", None)
            else:
                os.environ["CODEX_HOME"] = original
        print(
            "Native MCP config, redaction, chat overrides, catalog and stale-write checks passed"
        )

    async def configuration(self) -> None:
        fixture = Path(__file__).with_name("mcp_fixture.py").resolve()
        change = McpEdit(
            target=self.target,
            values=McpValues(
                command=sys.executable,
                args=[str(fixture)],
                env={"FIXTURE_TOKEN": "fixture-sentinel"},
            ),
        )
        before = self.config.read_bytes()
        preview = await self.mcp.preview(None, None, change)
        assert self.config.read_bytes() == before
        assert "fixture-sentinel" not in preview["diff"]
        result = await self.mcp.apply(None, None, change, preview["revision"])
        assert result["servers"][0]["protected"]["env"] == ["FIXTURE_TOKEN"]
        assert "fixture-sentinel" not in json.dumps(result)
        assert "# Preserve instructions" in self.config.read_text()
        update = McpEdit(target=self.target, values=McpValues(tool_timeout_sec=25.0))
        preview = await self.mcp.preview(None, None, update)
        await self.mcp.apply(None, None, update, preview["revision"])
        assert "fixture-sentinel" in self.config.read_text()

    async def connections(self) -> None:
        selected = [McpOverride(target=self.target, values=McpValues(enabled=True))]
        options = await self.mcp.initial(self.root, selected)
        started = await self.server.call(
            "thread/start", cwd=str(self.root), config=options
        )
        chat = Conversation(started["thread"]["id"], self.root, "fixture", loaded=True)
        self.mcp.save_initial(chat, selected)
        parameters, revision = self.mcp.overrides(chat)
        assert parameters == options and revision == chat.mcp_revision
        catalog = await self.mcp.catalog(chat)
        fixture = next(item for item in catalog["servers"] if item["name"] == "fixture")
        assert set(fixture["tools"]) == {"read_fixture", "review_fixture"}
        assert all("_meta" not in tool for tool in fixture["tools"].values())
        assert "fixture-sentinel" not in json.dumps(catalog)
        await self.server.call(
            "thread/inject_items",
            threadId=chat.id,
            items=[
                {
                    "type": "message",
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "Synthetic configuration fixture",
                        }
                    ],
                }
            ],
        )
        header = (
            await self.server.call("thread/read", threadId=chat.id, includeTurns=False)
        )["thread"]
        if header.get("path"):
            chat.rollout = Path(header["path"])
        self.chat = chat

    async def chat_overrides(self) -> None:
        assert self.chat.rollout and self.chat.rollout.is_file()
        change = McpEdit(target=self.target, values=McpValues(enabled=False))
        before = self.config.read_bytes()
        preview = await self.mcp.preview(self.root, self.chat, change)
        await self.mcp.apply(self.root, self.chat, change, preview["revision"])
        assert self.config.read_bytes() == before
        config, _ = self.mcp.overrides(self.chat)
        await self.server.call("thread/unsubscribe", threadId=self.chat.id)
        await self.server.call(
            "thread/resume", threadId=self.chat.id, config=config, excludeTurns=True
        )
        try:
            await self.server.call(
                "mcpServer/tool/call",
                threadId=self.chat.id,
                server="fixture",
                tool="read_fixture",
                arguments={},
            )
        except RuntimeError as error:
            assert "unknown MCP server" in str(error)
        else:
            raise AssertionError("A disabled session MCP server remained callable")
        restore = McpEdit(target=self.target, action="inherit", values=McpValues())
        preview = await self.mcp.preview(self.root, self.chat, restore)
        await self.mcp.apply(self.root, self.chat, restore, preview["revision"])
        config, _ = self.mcp.overrides(self.chat)
        assert config == {}
        await self.server.call("thread/unsubscribe", threadId=self.chat.id)
        await self.server.call(
            "thread/resume", threadId=self.chat.id, config=config, excludeTurns=True
        )
        result = await self.server.call(
            "mcpServer/tool/call",
            threadId=self.chat.id,
            server="fixture",
            tool="read_fixture",
            arguments={},
        )
        assert "fixture-ok" in json.dumps(result)
        assert self.config.read_bytes() == before

    async def conflicts(self) -> None:
        change = McpEdit(target=self.target, values=McpValues(enabled=False))
        preview = await self.mcp.preview(None, None, change)
        self.config.write_text(self.config.read_text() + "\n# External change\n")
        try:
            await self.mcp.apply(None, None, change, preview["revision"])
        except ValueError:
            pass
        else:
            raise AssertionError("Stale MCP configuration was accepted")

    async def project_settings(self) -> None:
        (self.root / ".codex").mkdir()
        (self.root / ".codex/harness.toml").write_text(
            'schema_version=1\nlanguages=["python"]\nanalyzers=["ruff"]\n'
        )
        instructions = self.root / "AGENTS.md"
        instructions.write_text("Keep user instructions\n")
        policy = ProjectPolicy(self.root, self.directory / "harness")
        policy.approve(policy.identity(policy.load()))
        before = self.config.read_bytes()
        change = McpEdit(target=self.target, values=McpValues(enabled=False))
        preview = await self.mcp.preview(self.root, None, change)
        view = await self.mcp.apply(self.root, None, change, preview["revision"])
        assert view["servers"][0]["settings"]["enabled"] is False
        assert instructions.read_text() == "Keep user instructions\n"
        assert self.config.read_bytes() == before
        policy.verify(policy.load())

    async def authorization(self) -> None:
        catalog = {"data": [{"name": "fixture", "tools": {}}], "nextCursor": None}
        result = {
            "authorizationUrl": "https://example.test/authorize",
            "loginId": "fixture",
        }
        with patch.object(
            self.server, "call", AsyncMock(side_effect=[catalog, result])
        ) as called:
            assert await self.mcp.login(self.chat, "fixture") == result
            assert called.call_args.args == ("mcpServer/oauth/login",)
        invalid = result | {"authorizationUrl": "javascript:alert(1)"}
        with patch.object(
            self.server, "call", AsyncMock(side_effect=[catalog, invalid])
        ):
            try:
                await self.mcp.login(self.chat, "fixture")
            except ValueError:
                pass
            else:
                raise AssertionError("An unsafe authorization URL was accepted")


if shutil.which("codex"):
    with TemporaryDirectory(prefix="harness-mcp-") as temporary:
        asyncio.run(McpSmoke(Path(temporary)).run())
else:
    print("Native MCP smoke skipped: Codex CLI is not installed")
