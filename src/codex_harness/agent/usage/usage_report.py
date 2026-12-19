from datetime import UTC, datetime

from .session_usage import SessionUsage
from .usage_thread import UsageThread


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
