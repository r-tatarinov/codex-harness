import asyncio
import json
import os
import stat
from collections.abc import AsyncIterator
from pathlib import Path

from codex_harness.agent.account.account import Account
from codex_harness.agent.account.account_info import AccountInfo
from codex_harness.agent.history.rollout import Rollout
from codex_harness.agent.history.thread_catalog import ThreadCatalog
from codex_harness.agent.usage.usage_report import UsageReport
from codex_harness.workspace.project_context import ProjectContext

from .session_usage import SessionUsage
from .usage_thread import UsageThread


class Usage:
    USAGE_REPORT = UsageReport
    READER = Rollout
    CACHE_LIMIT = 512

    def __init__(self, threads: ThreadCatalog, account: Account) -> None:
        self.threads = threads
        self.account = account
        self.cache: dict[Path, tuple[tuple, SessionUsage]] = {}
        self.reading = asyncio.Lock()
        self.generation = 0

    def account_changed(self) -> None:
        self.generation += 1
        self.cache = {}

    async def report(
        self, project: ProjectContext, include_unknown: bool
    ) -> AsyncIterator[bytes]:
        async with self.reading:
            generation = self.generation
            try:
                info = await self.account.read(details=False)
                threads = await self.threads.usage_threads(project, bool(info.userId))
                report = self.USAGE_REPORT(
                    threads, project.global_scope, include_unknown
                )
                self._check_scope(project, generation)
                yield self._message({"processed": 0, "total": len(threads)})
                for count, thread in enumerate(threads.values(), 1):
                    await asyncio.to_thread(
                        self._collect, report, thread, info.identity
                    )
                    self._check_scope(project, generation)
                    if count % 10 == 0:
                        yield self._message({"processed": count, "total": len(threads)})
                await self._descendants(project, report, info, generation)
                result = report.content()
                result["identified"] = all(info.identity)
                response = await asyncio.to_thread(self._message, {"report": result})
                self._check_scope(project, generation)
                yield response
            except (OSError, ValueError, KeyError, TypeError, RuntimeError):
                yield self._message({"error": "unavailable"})

    async def _descendants(
        self,
        project: ProjectContext,
        report: UsageReport,
        info: AccountInfo,
        generation: int,
    ) -> None:
        for key, usage in tuple(report.included.items()):
            if not usage.children or usage.children.issubset(report.threads):
                continue
            self._check_scope(project, generation)
            children = await self.threads.usage_threads(project, bool(info.userId), key)
            for child in children.values():
                if child.id in report.threads or not child.parent:
                    continue
                report.threads[child.id] = child
                await asyncio.to_thread(self._collect, report, child, info.identity)
            if not usage.children.issubset(report.threads):
                report.partial += 1

    def _check_scope(self, project: ProjectContext, generation: int) -> None:
        if self.threads.space.current is not project or self.generation != generation:
            raise ValueError("Workspace or account changed")

    def _collect(
        self,
        report: "UsageReport",
        thread: UsageThread,
        identity: tuple[str | None, str | None],
    ) -> None:
        try:
            usage = self._load(thread, identity)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
            report.skipped += 1
            return
        if usage:
            report.add(thread, usage)

    def _load(
        self, thread: UsageThread, identity: tuple[str | None, str | None]
    ) -> SessionUsage | None:
        path = thread.path
        self._check_path(path)
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Invalid history file")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise ValueError("Unexpected history owner")
        key = (
            thread,
            identity,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
        )
        cache = self.cache
        cached = cache.get(path)
        if cached and cached[0] == key:
            return cached[1]
        reader = self.READER(thread)
        with path.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                raise ValueError("History changed")
            usage = reader.read(stream, identity)
        if usage:
            if not cached and len(cache) >= self.CACHE_LIMIT:
                cache.pop(next(iter(cache)))
            cache[path] = key, usage
        return usage

    def _check_path(self, path: Path) -> None:
        home = self.threads.server.home
        if (
            path.suffix != ".jsonl"
            or not any(
                path.is_relative_to(home / name)
                for name in ("sessions", "archived_sessions")
            )
            or path.resolve(strict=True) != path
        ):
            raise ValueError("Unsupported Codex history path")

    @staticmethod
    def _message(data: dict) -> bytes:
        return json.dumps(data, separators=(",", ":"), allow_nan=False).encode() + b"\n"
