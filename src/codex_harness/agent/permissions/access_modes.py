import asyncio
import hashlib
import json
from pathlib import Path

from codex_harness.agent.conversations.conversation import Conversation
from codex_harness.agent.history.thread_sessions import ThreadSessions
from codex_harness.agent.mcp.mcp import Mcp

from .access_mode import ACCESS_MODES, AccessMode
from .access_plan import AccessPlan
from .permission_values import PermissionValues
from .permissions import Permissions


class AccessModes:
    def __init__(
        self, permissions: Permissions, mcp: Mcp, sessions: ThreadSessions
    ) -> None:
        self.permissions = permissions
        self.mcp = mcp
        self.configuration = permissions.configuration
        self.sessions = sessions

    async def preview(
        self,
        root: Path | None,
        chat: Conversation | None,
        values: PermissionValues,
        mode: AccessMode | None,
    ) -> dict:
        async with self.sessions.connection(chat if mode is not None else None):
            plan = await self._plan(root, chat, values, mode)
        return self.permissions.view(plan.snapshot) | {
            "revision": plan.confirmation if mode is not None else plan.revision,
            "configuration_revision": plan.revision,
            "diff": plan.diff,
        }

    async def apply(
        self,
        root: Path | None,
        chat: Conversation | None,
        values: PermissionValues,
        mode: AccessMode | None,
        revision: str,
    ) -> dict:
        async with (
            self.sessions.connection(chat if mode is not None else None),
            self.configuration.lock,
        ):
            plan = await self._plan(root, chat, values, mode)
            expected = plan.confirmation if mode is not None else plan.revision
            if expected != revision:
                raise ValueError("Access settings changed. Refresh the preview.")
            if chat is None:
                await self.configuration.apply(
                    plan.permissions,
                    root,
                    plan.snapshot.previous,
                    plan.mcp_proposed,
                    plan.snapshot.version,
                )
            else:
                await asyncio.to_thread(
                    self.configuration.write_many,
                    [
                        (plan.permissions, plan.snapshot.previous, plan.proposed),
                        (plan.mcp, plan.mcp_previous, plan.mcp_proposed),
                    ],
                )
        return await self.read(root, chat)

    async def read(
        self, root: Path | None, chat: Conversation | None, *, general: bool = False
    ) -> dict:
        plan = await self._plan(root, chat, None, None)
        snapshot = plan.snapshot
        view = self.permissions.view(snapshot)
        modes = []
        for mode, values in ACCESS_MODES.items():
            try:
                self.permissions.validate(snapshot, values, chat, general=general)
                allowed = True
            except ValueError:
                allowed = False
            modes.append(
                {
                    "id": mode,
                    "values": values.model_dump(exclude_none=True),
                    "allowed": allowed,
                }
            )
        selected = next(
            (
                key
                for key, values in ACCESS_MODES.items()
                if values.model_dump(exclude_none=True) == snapshot.values
            ),
            "custom",
        )
        return view | {"modes": modes, "mode": selected, "revision": plan.revision}

    async def _plan(
        self,
        root: Path | None,
        chat: Conversation | None,
        values: PermissionValues | None,
        mode: AccessMode | None,
    ) -> AccessPlan:
        snapshot = await self.permissions.snapshot(root, chat)
        _, mcp, previous, revision = await self.mcp.snapshot(root, chat)
        document = self.permissions.DOCUMENT(snapshot.path, chat=chat is not None)
        requested = ACCESS_MODES[mode] if mode is not None else values
        proposed = snapshot.previous
        if requested is not None:
            self.permissions.validate(snapshot, requested, chat)
            proposed = document.render(
                snapshot.previous, requested, preset=mode not in (None, "inherit")
            )
        if chat is None and previous != snapshot.previous:
            raise ValueError("Access settings changed. Refresh the preview.")
        combined = previous if chat else proposed
        diff = document.diff(snapshot.previous, proposed)
        if mode is not None:
            changes = await self.mcp.approval_changes(
                snapshot.native, mcp, previous, chat, mode
            )
            changes.sort(key=lambda change: change.target.path)
            for change in changes:
                combined = self.mcp.render(mcp, combined, chat, change)
            diff += "\n" + json.dumps(
                [change.model_dump(exclude_unset=True) for change in changes],
                ensure_ascii=False,
                indent=2,
            )
        if (
            chat
            and chat.loaded
            and combined != previous
            and (not chat.rollout or not chat.rollout.is_file())
        ):
            raise ValueError("Apply this access mode after the chat's first turn")
        return AccessPlan(
            snapshot,
            document,
            proposed,
            mcp,
            previous,
            combined,
            hashlib.sha256((snapshot.revision + revision).encode()).hexdigest(),
            diff,
        )
