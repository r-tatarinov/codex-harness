import asyncio
import hashlib
import json
from pathlib import Path

from ...checks.config import HARNESS_ROOT
from ...checks.locking import FileLock
from ...checks.projects.policy import ProjectPolicy
from .permission_document import PermissionDocument
from .permission_schema import (
    PermissionRuntime,
    PermissionSnapshot,
    PermissionValues,
)
from .protocol import AppServer
from .schema import Conversation


class Permissions:
    DOCUMENT = PermissionDocument
    POLICY = ProjectPolicy

    def __init__(
        self, server: AppServer, directory: Path, state_root: Path = HARNESS_ROOT
    ) -> None:
        self.server = server
        self.directory = directory / "permissions"
        self.lock = asyncio.Lock()
        self.state_root = state_root

    async def read(self, root: Path | None, chat: Conversation | None) -> dict:
        snapshot = await self._snapshot(root, chat)
        return self._view(snapshot)

    async def preview(
        self, root: Path | None, chat: Conversation | None, values: PermissionValues
    ) -> dict:
        snapshot = await self._snapshot(root, chat)
        self._validate(snapshot, values, chat)
        document = self.DOCUMENT(snapshot.path, chat=chat is not None)
        proposed = document.render(snapshot.previous, values)
        return self._view(snapshot) | {
            "diff": document.diff(snapshot.previous, proposed),
            "migration": (
                "sandbox_workspace_write"
                in {
                    edit["keyPath"]
                    for edit in document.edits(snapshot.previous, proposed)
                }
                if chat is None
                else False
            ),
        }

    async def apply(
        self,
        root: Path | None,
        chat: Conversation | None,
        values: PermissionValues,
        revision: str,
    ) -> dict:
        async with self.lock:
            snapshot = await self._snapshot(root, chat)
            if snapshot.revision != revision:
                raise ValueError(
                    "Permission configuration changed. Refresh the preview."
                )
            self._validate(snapshot, values, chat)
            document = self.DOCUMENT(snapshot.path, chat=chat is not None)
            proposed = document.render(snapshot.previous, values)
            if chat is not None:
                await asyncio.to_thread(
                    self._write, document, snapshot.previous, proposed
                )
            elif root is None:
                await self._write_user(document, snapshot, proposed)
            else:
                await self._write_project(document, snapshot, proposed, root)
        return await self.read(root, chat)

    async def runtime(self, chat: Conversation) -> PermissionRuntime:
        snapshot = await self._configuration(chat.root, chat)
        values = snapshot.effective
        options = {}
        for source, target in (
            ("approval_policy", "approvalPolicy"),
            ("approvals_reviewer", "approvalsReviewer"),
        ):
            if source in values:
                options[target] = values[source]
        named = snapshot.native.get("default_permissions") or snapshot.values.get(
            "default_permissions"
        )
        if chat.workspace != "global" and named:
            options["permissions"] = values["default_permissions"]
        elif chat.workspace != "global" and snapshot.native.get("sandbox_mode"):
            options["sandbox"] = snapshot.native["sandbox_mode"]
        if chat.workspace == "global":
            options["sandbox"] = (
                "read-only"
                if values.get("default_permissions") == ":read-only"
                else "workspace-write"
            )
        return PermissionRuntime(
            options,
            self._turn_parameters(chat, options, snapshot.native),
            snapshot.revision,
        )

    def forget(self, chat: Conversation) -> None:
        document = self.DOCUMENT(self._path(chat.root, chat), chat=True)
        document.read()
        document.path.unlink(missing_ok=True)
        document.path.with_suffix(".json.bak").unlink(missing_ok=True)

    async def _snapshot(
        self, root: Path | None, chat: Conversation | None = None
    ) -> PermissionSnapshot:
        snapshot = await self._configuration(root, chat)
        snapshot.requirements = (await self.server.call("configRequirements/read")).get(
            "requirements"
        ) or {}
        snapshot.profiles = await self._profiles(root)
        snapshot.revision = hashlib.sha256(
            json.dumps(
                [snapshot.revision, snapshot.requirements, snapshot.profiles],
                sort_keys=True,
            ).encode()
        ).hexdigest()
        return snapshot

    async def _configuration(
        self, root: Path | None, chat: Conversation | None
    ) -> PermissionSnapshot:
        await self.server.connect()
        current = await self.server.call(
            "config/read", cwd=str(root) if root else None, includeLayers=True
        )
        path = self._path(root, chat)
        document = self.DOCUMENT(path, chat=chat is not None)
        previous = await asyncio.to_thread(document.read)
        values = document.values(previous)
        effective = PermissionValues.from_config(current["config"]).model_dump(
            exclude_none=True
        )
        sources = {
            key: current.get("origins", {}).get(key, {}).get("name", {})
            for key in PermissionValues.model_fields
        }
        if "default_permissions" not in current["config"]:
            sources["default_permissions"] = (
                current.get("origins", {}).get("sandbox_mode", {}).get("name", {})
            )
        if chat is not None:
            effective.update(values)
            sources.update({key: {"type": "chat"} for key in values})
        layers = current.get("layers") or []
        revision = hashlib.sha256(
            json.dumps([str(path), current, previous], sort_keys=True).encode()
        ).hexdigest()
        version = next(
            (
                layer["version"]
                for layer in layers
                if layer["name"].get("file") == str(path)
            ),
            None,
        )
        warnings = [
            layer["disabledReason"] for layer in layers if layer.get("disabledReason")
        ]
        if chat is not None and chat.workspace == "global":
            effective["default_permissions"] = (
                ":read-only"
                if effective.get("default_permissions") == ":read-only"
                else ":workspace"
            )
            warnings.append("generalPermissionRestriction")
        return PermissionSnapshot(
            path,
            previous,
            revision,
            version,
            values,
            effective,
            sources,
            [],
            {},
            warnings,
            current["config"],
        )

    async def _profiles(self, root: Path | None) -> list[dict]:
        profiles = []
        cursor = None
        while True:
            page = await self.server.call(
                "permissionProfile/list", cwd=str(root) if root else None, cursor=cursor
            )
            profiles.extend(page["data"])
            cursor = page.get("nextCursor")
            if not cursor:
                return profiles

    def _path(self, root: Path | None, chat: Conversation | None) -> Path:
        if chat is not None:
            return self.directory / f"{chat.id}.json"
        return root / ".codex/config.toml" if root else self.server.home / "config.toml"

    def _validate(
        self,
        snapshot: PermissionSnapshot,
        values: PermissionValues,
        chat: Conversation | None,
    ) -> None:
        requested = values.model_dump(exclude_none=True)
        if (
            values.approval_policy == "untrusted"
            and snapshot.values.get("approval_policy") != "untrusted"
        ):
            raise ValueError(
                "Select a current approval policy; untrusted is preserved only for existing configurations"
            )
        self._allowed(snapshot.requirements, requested)
        profile = values.default_permissions
        if profile is not None and not any(
            p["id"] == profile and p["allowed"] for p in snapshot.profiles
        ):
            raise ValueError(
                "This permission profile is unavailable or restricted by Codex"
            )
        if (
            chat is not None
            and chat.workspace == "global"
            and profile not in (None, ":read-only", ":workspace")
        ):
            raise ValueError("General chats cannot grant additional access")

    def _allowed(self, requirements: dict, values: dict) -> None:
        fields = {
            "approval_policy": "allowedApprovalPolicies",
            "approvals_reviewer": "allowedApprovalsReviewers",
        }
        for field, rule in fields.items():
            permitted = requirements.get(rule)
            if (
                field in values
                and permitted is not None
                and values[field] not in permitted
            ):
                raise ValueError(f"Codex requirements restrict {field}")

    def _view(self, snapshot: PermissionSnapshot) -> dict:
        return {
            "values": snapshot.values,
            "effective": snapshot.effective,
            "sources": {
                key: value.get("type", "codex")
                for key, value in snapshot.sources.items()
            },
            "profiles": snapshot.profiles,
            "requirements": {
                key: snapshot.requirements[key]
                for key in (
                    "allowedApprovalPolicies",
                    "allowedApprovalsReviewers",
                    "allowedSandboxModes",
                )
                if key in snapshot.requirements
            },
            "revision": snapshot.revision,
            "warnings": snapshot.warnings,
        }

    async def _write_user(
        self, document: PermissionDocument, snapshot: PermissionSnapshot, proposed: str
    ) -> None:
        edits = document.edits(snapshot.previous, proposed)
        if edits:
            await self.server.call(
                "config/batchWrite",
                edits=edits,
                filePath=str(snapshot.path),
                expectedVersion=snapshot.version,
                reloadUserConfig=False,
            )

    async def _write_project(
        self,
        document: PermissionDocument,
        snapshot: PermissionSnapshot,
        proposed: str,
        root: Path,
    ) -> None:
        policy = self.POLICY(root, self.state_root)
        protected = policy.defaults.enabled or policy.project_config.is_file()
        expected = (
            await asyncio.to_thread(
                self._policy_change, policy, document.path, proposed
            )
            if protected
            else None
        )
        await asyncio.to_thread(self._write, document, snapshot.previous, proposed)
        try:
            await self.server.call("config/read", cwd=str(root), includeLayers=False)
            if expected is not None:
                await asyncio.to_thread(policy.approve, expected)
        except (RuntimeError, ValueError, OSError):
            await asyncio.to_thread(self._write, document, proposed, snapshot.previous)
            raise

    def _policy_change(self, policy: ProjectPolicy, path: Path, proposed: str) -> str:
        settings = policy.load()
        policy.verify(settings)
        return policy.identity(settings, proposed={path: proposed.encode()})

    def _write(
        self, document: PermissionDocument, previous: str, proposed: str
    ) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.directory.resolve() != self.directory:
            raise ValueError("Invalid permission storage")
        lock = FileLock(self.directory / "write.lock")
        with lock.held():
            document.write(proposed, previous)

    def _turn_parameters(self, chat: Conversation, options: dict, native: dict) -> dict:
        if "sandbox" not in options:
            return options
        parameters = {key: value for key, value in options.items() if key != "sandbox"}
        mode = options["sandbox"]
        if mode == "danger-full-access":
            parameters["sandboxPolicy"] = {"type": "dangerFullAccess"}
            return parameters
        if mode == "read-only":
            parameters["sandboxPolicy"] = {"type": "readOnly"}
            return parameters
        legacy = native.get("sandbox_workspace_write") or {}
        if chat.workspace == "global":
            legacy = {"exclude_slash_tmp": True, "exclude_tmpdir_env_var": True}
        parameters["sandboxPolicy"] = {
            "type": "workspaceWrite",
            "writableRoots": legacy.get("writable_roots", []),
            "networkAccess": legacy.get("network_access", False),
            "excludeSlashTmp": legacy.get("exclude_slash_tmp", False),
            "excludeTmpdirEnvVar": legacy.get("exclude_tmpdir_env_var", False),
        }
        return parameters
