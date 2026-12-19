import asyncio
from pathlib import Path

from codex_harness.agent.conversations.app_server import AppServer
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.file_lock import FileLock
from codex_harness.checks.projects.project_policy import ProjectPolicy

from .codex_document import CodexDocument


class CodexConfiguration:
    POLICY = ProjectPolicy

    def __init__(
        self, server: AppServer, directory: Path, state_root: Path = HARNESS_ROOT
    ) -> None:
        self.server = server
        self.directory = directory
        self.state_root = state_root
        self.lock = asyncio.Lock()

    async def apply(
        self,
        document: CodexDocument,
        root: Path | None,
        previous: str,
        proposed: str,
        version: str | None,
    ) -> None:
        if root is not None:
            await self._project(document, root, previous, proposed)
            return
        edits = document.edits(previous, proposed)
        if edits:
            await self.server.call(
                "config/batchWrite",
                edits=edits,
                filePath=str(document.path),
                expectedVersion=version,
                reloadUserConfig=False,
            )

    async def _project(
        self, document: CodexDocument, root: Path, previous: str, proposed: str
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
        await asyncio.to_thread(self.write, document, previous, proposed)
        try:
            await self.server.call("config/read", cwd=str(root), includeLayers=False)
            if expected is not None:
                await asyncio.to_thread(policy.approve, expected)
        except (RuntimeError, ValueError, OSError):
            await asyncio.to_thread(self.write, document, proposed, previous)
            raise

    def write(self, document: CodexDocument, previous: str, proposed: str) -> None:
        self.write_many([(document, previous, proposed)])

    def write_many(self, changes: list[tuple[CodexDocument, str, str]]) -> None:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.directory.resolve() != self.directory:
            raise ValueError("Invalid Codex configuration storage")
        lock = FileLock(self.directory / "codex-write.lock")
        with lock.held():
            for document, previous, _ in changes:
                if document.read() != previous:
                    raise ValueError(
                        "Codex configuration changed. Refresh the preview."
                    )
            committed = []
            try:
                for document, previous, proposed in changes:
                    if previous != proposed:
                        document.write(proposed, previous)
                        committed.append((document, previous, proposed))
            except (OSError, ValueError):
                for document, previous, proposed in reversed(committed):
                    document.write(previous, proposed)
                raise

    def _policy_change(self, policy: ProjectPolicy, path: Path, proposed: str) -> str:
        settings = policy.load()
        policy.verify(settings)
        return policy.identity(settings, proposed={path: proposed.encode()})
