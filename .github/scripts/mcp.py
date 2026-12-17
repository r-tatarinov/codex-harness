import asyncio
import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, Mock, patch

from codex_harness.checks.projects.policy import ProjectPolicy

from codex_harness.api.agent.access import AccessModes
from codex_harness.api.agent.approvals import Approvals
from codex_harness.api.agent.codex_configuration import CodexConfiguration
from codex_harness.api.agent.events import AgentEvents
from codex_harness.api.agent.history import History
from codex_harness.api.agent.mcp import Mcp
from codex_harness.api.agent.mcp_schema import (
    McpEdit,
    McpOverride,
    McpTarget,
    McpToolPolicy,
    McpValues,
)
from codex_harness.api.agent.memory import Memory
from codex_harness.api.agent.permission_schema import AccessMode, PermissionValues
from codex_harness.api.agent.permissions import Permissions
from codex_harness.api.agent.protocol import AppServer
from codex_harness.api.agent.schema import Conversation
from codex_harness.api.context import ProjectContext
from codex_harness.api.project_schema import ProjectRef
from codex_harness.api.workspace import Workspace


class McpSmoke:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.home = directory / "codex"
        self.home.mkdir()
        self.root = directory / "project"
        (self.root / ".git").mkdir(parents=True)
        self.config = self.home / "config.toml"
        self.config.write_text(
            '# Preserve instructions\napproval_policy = "on-request"\n'
            'sandbox_mode="workspace-write"\n'
            "[sandbox_workspace_write]\nnetwork_access=true\n"
            f'[projects.{json.dumps(str(self.root))}]\ntrust_level="trusted"\n'
        )
        self.server = AppServer(self.receive)
        self.events = AgentEvents(Approvals(self.server))
        self.writer = CodexConfiguration(
            self.server, directory / "panel", directory / "harness"
        )
        self.permissions = Permissions(
            self.server, directory / "panel", configuration=self.writer
        )
        self.mcp = Mcp(self.server, directory / "panel", self.writer, self.permissions)
        memory = Memory(self.server)
        memory.directory = directory / "notes"
        self.history = History(
            Mock(spec=Workspace),
            self.server,
            self.events,
            memory,
            self.permissions,
            self.mcp,
        )
        self.access = AccessModes(self.permissions, self.mcp, self.history)
        self.target = McpTarget(name="fixture")

    async def run(self) -> None:
        original = os.environ.get("CODEX_HOME")
        os.environ["CODEX_HOME"] = str(self.home)
        try:
            await self.server.connect()
            await self.configuration()
            await self.connections()
            await self.chat_overrides()
            await self.access_modes()
            await self.handoff()
            await self.initial_modes()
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
            "Native MCP access modes, handoff, redaction, overrides and stale-write checks passed"
        )

    def receive(self, message: dict) -> None:
        self.events.receive(message)

    async def configuration(self) -> None:
        fixture = Path(__file__).with_name("mcp_fixture.py").resolve()
        change = McpEdit(
            target=self.target,
            values=McpValues(
                command=sys.executable,
                args=[str(fixture)],
                env={"FIXTURE_TOKEN": "fixture-sentinel"},
                tools={"review_fixture": McpToolPolicy(approval_mode="prompt")},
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
        self.events.threads[chat.id] = chat

    async def chat_overrides(self) -> None:
        assert self.chat.rollout and self.chat.rollout.is_file()
        change = McpEdit(target=self.target, values=McpValues(enabled=False))
        before = self.config.read_bytes()
        preview = await self.mcp.preview(self.root, self.chat, change)
        await self.mcp.apply(self.root, self.chat, change, preview["revision"])
        assert self.config.read_bytes() == before
        config, _ = self.mcp.overrides(self.chat)
        await self.history.resume(self.chat)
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
        await self.history.resume(self.chat)
        result = await self.server.call(
            "mcpServer/tool/call",
            threadId=self.chat.id,
            server="fixture",
            tool="read_fixture",
            arguments={},
        )
        assert "fixture-ok" in json.dumps(result)
        assert self.config.read_bytes() == before

    async def access_modes(self) -> None:
        viewer: asyncio.Queue = asyncio.Queue()
        self.events.listeners[viewer] = self.chat
        values = PermissionValues()
        before = self.config.read_bytes()
        plan = await self.access.preview(None, None, values, "full-access")
        assert self.config.read_bytes() == before
        assert "fixture-sentinel" not in plan["diff"]
        assert "network_access" in plan["diff"]
        view = await self.access.apply(
            None, None, values, "full-access", plan["revision"]
        )
        assert view["mode"] == "full-access"
        assert view["effective"]["approval_policy"] == "never"
        mcp = await self.mcp.read(None, None)
        policy = mcp["servers"][0]["settings"]
        assert policy["default_tools_approval_mode"] == "approve"
        assert policy["tools"]["review_fixture"]["approval_mode"] == "approve"
        assert "# Preserve instructions" in self.config.read_text()
        assert "fixture-sentinel" in self.config.read_text()
        assert "sandbox_workspace_write" not in self.config.read_text()
        await self.history.resume(self.chat)
        assert self.chat.approval == "never"
        result = await self.server.call(
            "mcpServer/tool/call",
            threadId=self.chat.id,
            server="fixture",
            tool="review_fixture",
            arguments={},
        )
        assert "fixture-ok" in json.dumps(result)
        assert not self.chat.requests
        plan = await self.access.preview(self.root, None, values, "auto")
        await self.access.apply(self.root, None, values, "auto", plan["revision"])
        await self.history.resume(self.chat)
        assert self.chat.approval == "on-request"
        before = self.config.read_bytes()
        plan = await self.access.preview(self.root, self.chat, values, "full-access")
        await self.access.apply(
            self.root, self.chat, values, "full-access", plan["revision"]
        )
        assert self.config.read_bytes() == before
        await self.history.resume(self.chat)
        assert self.chat.approval == "never"
        plan = await self.access.preview(self.root, self.chat, values, "inherit")
        await self.access.apply(
            self.root, self.chat, values, "inherit", plan["revision"]
        )
        await self.history.resume(self.chat)
        assert self.chat.approval == "on-request"
        await self.access_conflicts()
        del self.events.listeners[viewer]

    async def access_conflicts(self) -> None:
        values = PermissionValues()
        plan = await self.access.preview(self.root, self.chat, values, "full-access")
        catalog = await self.mcp.catalog(self.chat)
        catalog["servers"].append(
            {
                "name": "codex_apps",
                "tools": {"fixture": {"connectorId": "fixture-app"}},
            }
        )
        with patch.object(self.mcp, "catalog", AsyncMock(return_value=catalog)):
            try:
                await self.access.apply(
                    self.root, self.chat, values, "full-access", plan["revision"]
                )
            except ValueError:
                pass
            else:
                raise AssertionError("A changed MCP inventory was not reviewed")
        change = McpEdit(
            target=self.target,
            values=McpValues(
                tools={"read_fixture": McpToolPolicy(approval_mode="prompt")}
            ),
        )
        preview = await self.mcp.preview(self.root, self.chat, change)
        await self.mcp.apply(self.root, self.chat, change, preview["revision"])
        try:
            await self.access.apply(
                self.root, self.chat, values, "full-access", plan["revision"]
            )
        except ValueError:
            pass
        else:
            raise AssertionError("A stale combined access plan was accepted")
        plan = await self.access.preview(self.root, self.chat, values, "full-access")
        permission_file = self.permissions.directory / f"{self.chat.id}.json"
        before = permission_file.read_text()
        with patch.object(
            self.mcp.DOCUMENT, "write", side_effect=OSError("fixture disk error")
        ):
            try:
                await self.access.apply(
                    self.root, self.chat, values, "full-access", plan["revision"]
                )
            except OSError:
                pass
            else:
                raise AssertionError("A failed MCP write was reported as saved")
        assert permission_file.read_text() == before

    async def handoff(self) -> None:
        first: asyncio.Queue = asyncio.Queue()
        second: asyncio.Queue = asyncio.Queue()
        self.events.listeners.update({first: self.chat, second: self.chat})
        await self.history.release(self.chat)
        assert self.chat.loaded
        del self.events.listeners[first]
        await self.history.release(self.chat)
        assert self.chat.loaded
        del self.events.listeners[second]
        self.chat.turn = "synthetic-active-turn"
        await self.history.release(self.chat)
        assert self.chat.loaded
        self.chat.turn = ""
        self.chat.rollout = None
        self.chat.started.set()
        await self.history.release(self.chat)
        assert not self.chat.loaded and self.chat.unloaded.is_set()
        plan = await self.access.preview(
            self.root, self.chat, PermissionValues(), "full-access"
        )
        assert plan["revision"] and not self.chat.loaded
        other = AppServer(lambda message: None)
        await other.connect()
        try:
            response = await other.call(
                "thread/resume", threadId=self.chat.id, excludeTurns=True
            )
            assert Path(response["cwd"]) == self.root
        finally:
            await other.close()
        await self.server.call("thread/read", threadId=self.chat.id, includeTurns=False)
        assert not self.chat.loaded
        await asyncio.gather(
            self.history.resume(self.chat), self.history.resume(self.chat)
        )
        assert self.chat.loaded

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

    async def initial_modes(self) -> None:
        project = Mock(
            spec=ProjectContext, root=self.root, ref=ProjectRef.from_root(self.root)
        )
        before = self.config.read_bytes()
        policies: dict[AccessMode, str] = {
            "full-access": "never",
            "auto": "on-request",
            "read-only": "on-request",
        }
        for mode, policy in policies.items():
            chat = await self.history.create(
                project, project.ref.id, access=mode, confirmed=True
            )
            assert chat.approval == policy
            assert self.config.read_bytes() == before
            runtime = await self.permissions.runtime(chat)
            assert runtime.thread["approvalPolicy"] == policy
            assert (
                runtime.thread["permissions"]
                == {
                    "full-access": ":danger-full-access",
                    "auto": ":workspace",
                    "read-only": ":read-only",
                }[mode]
            )
            catalog = await self.mcp.read(self.root, chat)
            assert catalog["servers"][0]["settings"]["default_tools_approval_mode"] == (
                "approve" if mode == "full-access" else "auto"
            )
            await self.history._unsubscribe(chat)
        try:
            await self.history.create(project, project.ref.id, access="full-access")
        except ValueError:
            pass
        else:
            raise AssertionError("An unconfirmed initial access mode was accepted")
        general = Mock(
            spec=ProjectContext,
            root=self.root,
            ref=ProjectRef(id="global", name="Global", root=""),
        )
        with patch.object(self.history, "GENERAL", self.directory / "general"):
            try:
                await self.history.create(
                    general, "global", access="full-access", confirmed=True
                )
            except ValueError:
                pass
            else:
                raise AssertionError("A general chat received full filesystem access")

    async def project_settings(self) -> None:
        (self.root / ".codex").mkdir(exist_ok=True)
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
