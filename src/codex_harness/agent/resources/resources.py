import os
import shutil
import time
from pathlib import Path

import psutil

from codex_harness.agent.conversations.conversation import Conversation


class Resources:
    PROCESS = psutil.Process

    def __init__(self) -> None:
        self.user = self.PROCESS().username()
        self.samples: dict[tuple[int, float], tuple[float, float]] = {}
        self.peaks: dict[str, int] = {}

    def measure(
        self,
        scope: str,
        root: Path,
        server: int | None,
        terminals: dict[int, str],
        chats: list[Conversation],
        home: Path,
    ) -> dict:
        workspaces = {chat.id: chat.workspace for chat in chats}
        processes = []
        shared = scope != "global" and not terminals and server is not None
        memory = 0
        cpu = 0.0
        moment = time.monotonic()
        observed = (
            {server: "Codex"}
            if shared and server
            else self._processes(server, terminals, scope)
        )
        for pid, label in observed.items():
            try:
                process = self.PROCESS(pid)
                with process.oneshot():
                    rss = process.memory_info().rss
                    percent = self._cpu(process, moment)
                    processes.append(
                        {
                            "pid": pid,
                            "parent": process.ppid(),
                            "started": process.create_time(),
                            "workspace": workspaces.get(label),
                            "name": process.name(),
                            "rss": rss,
                            "cpu": percent,
                            "thread": label,
                        }
                    )
                memory += rss
                cpu += percent
            except psutil.Error:
                continue
        self.samples = {k: v for k, v in self.samples.items() if moment - v[0] < 60}
        key = "app-server" if shared else scope
        self.peaks[key] = max(memory, self.peaks.get(key, 0))
        disk = shutil.disk_usage(root)
        return {
            "rss": memory,
            "peak": self.peaks[key],
            "cpu": cpu,
            "processes": processes,
            "free": disk.free,
            "used": disk.used,
            "sessions": sum(self._size(chat, home) for chat in chats),
            "shared": shared,
        }

    def _cpu(self, process: psutil.Process, now: float) -> float:
        key = process.pid, process.create_time()
        times = process.cpu_times()
        usage = times.user + times.system
        previous = self.samples.get(key)
        self.samples[key] = (now, usage)
        if not previous or now <= previous[0]:
            return 0
        return max(0, (usage - previous[1]) * 100 / (now - previous[0]))

    def _processes(
        self, server: int | None, terminals: dict[int, str], scope: str
    ) -> dict[int, str]:
        result = {}
        if scope == "global":
            result[os.getpid()] = "Harness"
            if server:
                result[server] = "Codex"
            for process in psutil.process_iter(["name", "username"]):
                if (
                    process.info["name"] in ("codex", "codex.exe")
                    and process.info["username"] == self.user
                ):
                    result.setdefault(process.pid, "Codex")
        result.update(terminals)
        for pid, label in reversed(list(result.items())):
            try:
                for child in self.PROCESS(pid).children(recursive=True):
                    result.setdefault(child.pid, label)
            except psutil.Error:
                continue
        return result

    def _size(self, chat: Conversation, home: Path) -> int:
        path = chat.rollout
        if (
            not path
            or not path.is_relative_to(home / "sessions")
            or path.resolve() != path
        ):
            return 0
        try:
            info = path.stat()
        except OSError:
            return 0
        return info.st_blocks * 512 if hasattr(info, "st_blocks") else info.st_size
