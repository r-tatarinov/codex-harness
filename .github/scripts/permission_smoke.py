import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from approval_protocol import ApprovalProtocol
from smoke_directory import SmokeDirectory

from codex_harness.agent.approvals.approvals import Approvals
from codex_harness.agent.conversations.agent_events import AgentEvents
from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.agent.conversations.conversation import Conversation
from codex_harness.agent.permissions.permission_document import PermissionDocument
from codex_harness.agent.permissions.permission_values import PermissionValues
from codex_harness.agent.permissions.permissions import Permissions
from codex_harness.agent.skills.skills import Skills
from codex_harness.checks.projects.project_policy import ProjectPolicy
from codex_harness.desktop.codex_runtime import CodexRuntime


class PermissionSmoke:
    AGENT_EVENTS = AgentEvents
    APP_SERVER = AppServer
    APPROVAL_PROTOCOL = ApprovalProtocol
    APPROVALS = Approvals
    PERMISSION_DOCUMENT = PermissionDocument
    PERMISSIONS = Permissions
    PROJECT_POLICY = ProjectPolicy
    SKILLS = Skills

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.root = directory / "workspace"
        self.root.mkdir()
        (self.root / ".git").mkdir()
        (self.root / ".codex").mkdir()
        self.home = directory / "codex"
        self.home.mkdir()
        self.user = self.home / "config.toml"
        self.user.write_text(
            'approval_policy = "on-request"\napprovals_reviewer = "user"\n'
            'sandbox_mode = "workspace-write"\n# Keep this setting\n'
            "[sandbox_workspace_write]\nnetwork_access = true\n"
            f'[projects.{json.dumps(str(self.root))}]\ntrust_level = "trusted"\n',
            encoding="utf-8",
        )
        self.server = self.APP_SERVER(lambda message: None)
        self.permissions = self.PERMISSIONS(
            self.server, directory / "panel", directory / "harness"
        )

    async def run(self) -> None:
        original = os.environ.get("CODEX_HOME")
        os.environ["CODEX_HOME"] = str(self.home)
        try:
            await self.server.connect()
            assert self.server.home == self.home
            await self.user_settings()
            await self.project_settings()
            await self.chat_settings()
            await self.skills()
            await self.conflicts()
        finally:
            await self.server.close()
            if original is None:
                os.environ.pop("CODEX_HOME", None)
            else:
                os.environ["CODEX_HOME"] = original
        self.approvals()
        self.approval_rules()
        self.documents()
        print(
            "Permissions smoke: native config, inheritance, project policy, chat overrides, skills, conflicts and approval decisions passed"
        )

    async def user_settings(self) -> None:
        view = await self.permissions.read(None, None)
        assert view["effective"]["approval_policy"] == "on-request"
        previous = self.user.read_bytes()
        values = PermissionValues.model_validate(
            view["values"] | {"approval_policy": "never"}
        )
        preview = await self.permissions.preview(None, None, values)
        assert self.user.read_bytes() == previous
        assert "never" in preview["diff"]
        updated = await self.permissions.apply(None, None, values, preview["revision"])
        assert updated["effective"]["approval_policy"] == "never"
        assert "# Keep this setting" in self.user.read_text()
        assert "network_access = true" in self.user.read_text()

    async def project_settings(self) -> None:
        (self.root / ".codex/harness.toml").write_text(
            'schema_version = 1\nlanguages = ["python"]\nanalyzers = ["ruff"]\n',
            encoding="utf-8",
        )
        policy = self.PROJECT_POLICY(self.root, self.directory / "harness")
        policy.approve(policy.identity(policy.load()))
        instructions = self.root / "AGENTS.md"
        instructions.write_text("Keep user instructions\n", encoding="utf-8")
        view = await self.permissions.read(self.root, None)
        assert view["effective"]["approval_policy"] == "never"
        values = PermissionValues(approval_policy="on-request")
        updated = await self.permissions.apply(
            self.root, None, values, view["revision"]
        )
        assert updated["effective"]["approval_policy"] == "on-request"
        assert instructions.read_text() == "Keep user instructions\n"
        policy.verify(policy.load())
        assert "never" in self.user.read_text()
        view = await self.permissions.read(self.root, None)
        values = PermissionValues(
            approval_policy="on-request", default_permissions=":read-only"
        )
        await self.permissions.apply(self.root, None, values, view["revision"])
        started = await self.server.call(
            "thread/start", cwd=str(self.root), ephemeral=True
        )
        assert started["sandbox"]["type"] == "readOnly"
        view = await self.permissions.read(self.root, None)
        await self.permissions.apply(
            self.root,
            None,
            PermissionValues(approval_policy="on-request"),
            view["revision"],
        )

    async def chat_settings(self) -> None:
        started = await self.server.call(
            "thread/start", cwd=str(self.root), ephemeral=True
        )
        chat = Conversation(started["thread"]["id"], self.root, "example", loaded=True)
        view = await self.permissions.read(self.root, chat)
        values = PermissionValues(approval_policy="never")
        await self.permissions.apply(self.root, chat, values, view["revision"])
        runtime = await self.permissions.runtime(chat)
        parameters = runtime.thread
        assert parameters["approvalPolicy"] == "never"
        assert "permissions" not in parameters
        parameters = runtime.turn
        assert parameters.get("sandboxPolicy") == started["sandbox"], (
            parameters.get("sandboxPolicy"),
            started["sandbox"],
        )
        await self.server.call("thread/settings/update", threadId=chat.id, **parameters)
        view = await self.permissions.read(self.root, chat)
        assert view["sources"]["approval_policy"] == "chat"
        await self.permissions.apply(
            self.root, chat, PermissionValues(), view["revision"]
        )
        runtime = await self.permissions.runtime(chat)
        parameters = runtime.thread
        assert parameters["approvalPolicy"] == "on-request"
        view = await self.permissions.read(self.root, chat)
        assert view["effective"]["approval_policy"] == "on-request"
        await self.server.call(
            "thread/settings/update",
            threadId=chat.id,
            **runtime.turn,
        )
        user = await self.permissions.read(None, None)
        original = PermissionValues.model_validate(user["values"])
        full = original.model_copy(
            update={"default_permissions": ":danger-full-access"}
        )
        await self.permissions.apply(None, None, full, user["revision"])
        runtime = await self.permissions.runtime(chat)
        assert runtime.turn["sandboxPolicy"] == {"type": "dangerFullAccess"}
        await self.server.call(
            "thread/settings/update", threadId=chat.id, **runtime.turn
        )
        user = await self.permissions.read(None, None)
        await self.permissions.apply(None, None, original, user["revision"])

    async def conflicts(self) -> None:
        view = await self.permissions.read(self.root, None)
        path = self.root / ".codex/config.toml"
        previous = path.read_text()
        path.write_text(previous + "\n# External edit\n")
        try:
            await self.permissions.apply(
                self.root, None, PermissionValues(), view["revision"]
            )
        except ValueError:
            pass
        else:
            raise AssertionError("A stale permission plan was accepted")
        assert "# External edit" in path.read_text()
        other = self.directory / "outside.toml"
        other.write_text(previous)
        path.unlink()
        path.symlink_to(other)
        document = self.PERMISSION_DOCUMENT(path)
        try:
            document.read()
        except ValueError:
            pass
        else:
            raise AssertionError("Symlinked permission configuration was accepted")

    async def skills(self) -> None:
        global_root = self.directory / "global-skills/global-example"
        global_root.mkdir(parents=True)
        global_path = global_root / "SKILL.md"
        global_path.write_text(
            "---\nname: global-example\ndescription: A synthetic global skill.\n---\nUse the configured conventions.\n"
        )
        await self.server.call(
            "skills/extraRoots/set", extraRoots=[str(global_root.parent)]
        )
        directory = self.root / ".agents/skills/example-skill"
        directory.mkdir(parents=True)
        path = directory / "SKILL.md"
        path.write_text(
            "---\nname: example-skill\ndescription: Review a synthetic example.\n---\nUse the project conventions.\n"
        )
        skills = self.SKILLS(self.server)
        global_catalog = await skills.catalog(None, refresh=True)
        assert any(
            skill["path"] == str(global_path) and skill["scope"] == "user"
            for skill in global_catalog["skills"]
        )
        catalog = await skills.catalog(self.root, refresh=True)
        assert any(
            skill["path"] == str(path) and skill["scope"] == "repo"
            for skill in catalog["skills"]
        )
        assert (await skills.configure(self.root, str(path), False))["enabled"] is False
        content = [{"type": "text", "text": "Review the example"}]
        try:
            await skills.attach(self.root, content, [str(path)])
        except ValueError:
            pass
        else:
            raise AssertionError("A disabled skill was attached")
        assert content == [{"type": "text", "text": "Review the example"}]
        assert (await skills.configure(self.root, str(path), True))["enabled"] is True
        await skills.attach(self.root, content, [str(path), str(path)])
        assert content[0]["text"].startswith("$example-skill\n")
        assert content[1:] == [
            {"type": "skill", "name": "example-skill", "path": str(path)}
        ]
        previous = self.user.read_bytes()
        try:
            await skills.configure(self.root, str(self.root / "unknown.md"), False)
        except ValueError:
            pass
        else:
            raise AssertionError("An arbitrary skill path was accepted")
        assert previous == self.user.read_bytes()

    def approvals(self) -> None:
        server = self.APPROVAL_PROTOCOL()
        approvals = self.APPROVALS(server)
        events = self.AGENT_EVENTS(approvals)
        chat = Conversation("example", self.root, "example", turn="turn")
        events.threads[chat.id] = chat
        event = {
            "id": 1,
            "method": "item/commandExecution/requestApproval",
            "params": {
                "threadId": chat.id,
                "turnId": "turn",
                "itemId": "command",
                "availableDecisions": ["acceptForSession", "decline"],
            },
        }
        events.receive(event)
        approvals.respond(chat, "1", False, {}, "0")
        assert server.sent[-1]["result"] == {"decision": "acceptForSession"}
        assert not chat.requests
        try:
            approvals.respond(chat, "1", True, {})
        except ValueError:
            pass
        else:
            raise AssertionError("An approval was replayed")
        chat.workspace = "global"
        events.receive(event)
        assert all(
            choice["label"] == "rejectChat" for choice in chat.requests["1"]["choices"]
        )
        try:
            approvals.respond(chat, "1", False, {}, "0")
        except ValueError:
            pass
        else:
            raise AssertionError("General chat permissions were expanded")

    def documents(self) -> None:
        document = self.PERMISSION_DOCUMENT(self.user)
        previous = '# Comment\napproval_policy = "never"\n[other]\nvalue = 1\n'
        changed = document.render(
            previous, PermissionValues(approval_policy="on-request")
        )
        assert (
            "# Comment" in changed and "[other]" in changed and "value = 1" in changed
        )
        reset = document.render(changed, PermissionValues())
        assert "approval_policy" not in reset
        assert "[other]" in reset
        values = PermissionValues.from_config(
            {
                "approval_policy": {
                    "granular": {
                        "sandbox_approval": True,
                        "rules": True,
                        "mcp_elicitations": False,
                    }
                },
                "approvals_reviewer": "guardian_subagent",
            }
        )
        assert values.approvals_reviewer == "auto_review"
        assert (
            values.model_dump()["approval_policy"]["granular"]["skill_approval"]
            is False
        )

    def approval_rules(self) -> None:
        server = self.APPROVAL_PROTOCOL()
        approvals = self.APPROVALS(server)
        events = self.AGENT_EVENTS(approvals)
        chat = Conversation("rules", self.root, "example", turn="turn")
        events.threads[chat.id] = chat
        rule = {
            "acceptWithExecpolicyAmendment": {"execpolicy_amendment": ["git", "status"]}
        }
        data = {
            "threadId": chat.id,
            "turnId": "turn",
            "availableDecisions": [rule, "decline"],
        }
        events.receive(
            {"id": 2, "method": "item/commandExecution/requestApproval", "params": data}
        )
        assert "result" not in chat.requests["2"]["choices"][0]
        approvals.respond(chat, "2", False, {}, "0")
        assert server.sent[-1]["result"] == {"decision": rule}
        events.receive(
            {
                "id": 3,
                "method": "item/permissions/requestApproval",
                "params": {
                    "threadId": chat.id,
                    "turnId": "turn",
                    "permissions": {"network": {"enabled": True}},
                },
            }
        )
        approvals.respond(chat, "3", False, {}, "session")
        assert server.sent[-1]["result"] == {
            "permissions": {"network": {"enabled": True}},
            "scope": "session",
        }
        data.update(
            kind="humanCommand",
            availableDecisions=["acceptForSession", "accept", "decline"],
        )
        events.receive(
            {"id": 4, "method": "item/commandExecution/requestApproval", "params": data}
        )
        assert all(
            choice["label"] != "approveSession"
            for choice in chat.requests["4"]["choices"]
        )
        try:
            approvals.respond(chat, "4", False, {}, "999")
        except ValueError:
            pass
        else:
            raise AssertionError("A mandatory human checkpoint was bypassed")


if CodexRuntime().executable:
    with SmokeDirectory(prefix="harness-permissions-") as temporary:
        asyncio.run(PermissionSmoke(Path(temporary).resolve()).run())
else:
    print("Native permissions smoke skipped: Codex CLI or Desktop executable not found")
