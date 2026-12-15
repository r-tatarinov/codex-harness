import asyncio
import json
import os
import stat
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

from ..context import ProjectContext
from .account import Account
from .history import History
from .rollout import Rollout
from .usage_schema import SessionUsage, UsageThread


class Usage:
    READER = Rollout
    CACHE_LIMIT = 512

    def __init__(self, history: History, account: Account) -> None:
        self.history = history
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
                threads = await self.history.usage_threads(project, bool(info.userId))
                report = UsageReport(threads, project.global_scope, include_unknown)
                self._check_scope(project, generation)
                yield self._message({"processed": 0, "total": len(threads)})
                for count, thread in enumerate(threads.values(), 1):
                    await asyncio.to_thread(
                        self._collect, report, thread, info.identity
                    )
                    self._check_scope(project, generation)
                    if count % 10 == 0:
                        yield self._message({"processed": count, "total": len(threads)})
                result = report.content()
                result["identified"] = all(info.identity)
                response = await asyncio.to_thread(self._message, {"report": result})
                self._check_scope(project, generation)
                yield response
            except (OSError, ValueError, KeyError, TypeError, RuntimeError):
                yield self._message({"error": "unavailable"})

    def _check_scope(self, project: ProjectContext, generation: int) -> None:
        if self.history.space.current is not project or self.generation != generation:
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
        home = self.history.server.home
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


class UsageReport:
    def __init__(
        self, threads: dict[str, UsageThread], global_scope: bool, include_unknown: bool
    ) -> None:
        self.threads = threads
        self.global_scope = global_scope
        self.include_unknown = include_unknown
        self.included: dict[str, SessionUsage] = {}
        self.limits: dict[tuple[str, str], dict] = {}
        self.skipped = 0
        self.unknown = 0
        self.partial = 0
        self.legacy = 0

    def add(self, thread: UsageThread, usage: SessionUsage) -> None:
        if usage.unknown:
            self.unknown += 1
            if not self.include_unknown:
                return
        self.included[thread.id] = usage
        if usage.partial:
            self.partial += 1
        if usage.legacy:
            self.legacy += 1
        if self.global_scope:
            for key, snapshot in usage.limits.items():
                previous = self.limits.get(key)
                if not previous or snapshot["time"] > previous["time"]:
                    self.limits[key] = snapshot

    def _owner(self, thread: UsageThread) -> UsageThread | None:
        seen: set[str] = set()
        while thread.parent:
            seen.add(thread.id)
            parent = self.threads.get(thread.parent)
            if (
                not parent
                or parent.id not in self.included
                or parent.workspace != thread.workspace
                or parent.id in seen
            ):
                return None
            thread = parent
        return thread

    def content(self) -> dict:
        sessions: dict[str, dict] = {}
        skipped = self.skipped
        for key, usage in self.included.items():
            if not usage.rows:
                continue
            owner = self._owner(self.threads[key])
            if not owner:
                skipped += 1
                continue
            session = sessions.setdefault(
                owner.id,
                {
                    "id": owner.id,
                    "workspace": owner.workspace,
                    "title": owner.title,
                    "archived": owner.archived,
                    "unknown": self.included[owner.id].unknown,
                    "rows": [],
                },
            )
            session["unknown"] |= usage.unknown
            session["rows"].extend(usage.rows.values())
        return {
            "today": datetime.now(UTC).astimezone().date().isoformat(),
            "sessions": list(sessions.values()),
            "limits": list(self.limits.values()),
            "unknown": self.unknown,
            "skipped": skipped,
            "partial": self.partial,
            "legacy": self.legacy,
        }
