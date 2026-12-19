import hashlib
import os
import re
import secrets
import stat
import subprocess
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import psutil

from codex_harness.checks.config import HARNESS_ROOT


class Storage:
    CACHE = re.compile(r"\.ruff_cache/\d+(?:\.\d+){2}/\d+$")
    LOG = re.compile(r"server-\d+\.log(?:\.\d+)?$")

    def __init__(self) -> None:
        self.plans: dict[str, tuple[float, Path, list[dict]]] = {}

    def read(self, root: Path, global_scope: bool, key: str) -> dict:
        for record in self.scan(root, global_scope)["items"]:
            if record["id"] == key and record["readable"]:
                return {"text": Path(record["path"]).read_text("utf-8")}
        raise ValueError("Preview unavailable")

    def preview(self, root: Path, global_scope: bool, keys: set[str]) -> dict:
        records = [
            item
            for item in self.scan(root, global_scope)["items"]
            if item["id"] in keys and item["eligible"]
        ]
        if len(records) != len(keys):
            raise ValueError("Selection changed or protected")
        key = secrets.token_urlsafe(24)
        self.plans = {key: (time.monotonic() + 60, root, records)}
        return {
            "id": key,
            "bytes": sum(r["size"] for r in records),
            "files": [r["path"] for r in records],
        }

    def scan(self, root: Path, global_scope: bool) -> dict:
        items = []
        limited = False
        for directory, kind in self._locations(root, global_scope):
            if directory.resolve() != directory or not directory.is_dir():
                continue
            for path in self._files(directory, kind):
                try:
                    record = self._inspect(path, kind, root)
                except OSError:
                    continue
                if record:
                    items.append(record)
                if len(items) >= 2500:
                    limited = True
                    break
            if limited:
                break
        candidates = [item for item in items if item["eligible"]]
        blocked = self._protected(root, candidates)
        for record in candidates:
            if record["path"] in blocked:
                record.update(eligible=False, reason=blocked[record["path"]])
        return {"items": items, "limited": limited}

    def _locations(self, root: Path, global_scope: bool) -> list[tuple[Path, str]]:
        if global_scope:
            return [
                (HARNESS_ROOT / "ui", "logs"),
                (HARNESS_ROOT / "state", "state"),
                (Path.home() / ".codex/log", "logs"),
                (Path(tempfile.gettempdir()), "temp"),
            ]
        return [
            (root / name, "cache")
            for name in (
                ".ruff_cache",
                ".mypy_cache",
                ".pytest_cache",
                "node_modules/.cache",
            )
        ] + [
            (root / name, "build")
            for name in ("dist", "build", "coverage", "test-results", ".playwright-mcp")
        ]

    def _files(self, root: Path, kind: str) -> Iterator[Path]:
        if kind in {"temp", "logs"}:
            yield from root.iterdir()
            return
        for directory, folders, files in os.walk(root, followlinks=False):
            folders[:] = [
                f
                for f in folders
                if f not in {".git", "node_modules"}
                and not (Path(directory) / f).is_symlink()
            ]
            for name in files:
                yield Path(directory) / name

    def remove(self, root: Path, key: str) -> dict:
        plan = self.plans.pop(key, None)
        if not plan or plan[1] != root or time.monotonic() > plan[0]:
            raise ValueError("Preview expired")
        records = plan[2]
        if self._protected(root, records):
            raise ValueError("Selection changed or protected")
        removed = 0
        errors = []
        for record in records:
            path = Path(record["path"])
            try:
                self._remove_file(root, path, record)
                removed += record["size"]
            except (OSError, ValueError) as exc:
                errors.append(f"{path}: {exc}")
        return {"removed": removed, "errors": errors}

    def _protected(self, root: Path, records: list[dict]) -> dict[str, str]:
        paths = {item["path"] for item in records}
        if not paths:
            return {}
        protected: dict[str, str] = {}
        if any(item["kind"] == "cache" for item in records):
            try:
                protected = dict.fromkeys(paths & self._tracked(root), "tracked")
            except (OSError, subprocess.SubprocessError):
                return dict.fromkeys(paths, "unverified")
        user = psutil.Process().username()
        for process in psutil.process_iter(["username", "status"]):
            if (
                process.info["status"] == psutil.STATUS_ZOMBIE
                or process.info["username"] != user
            ):
                continue
            try:
                for item in process.open_files():
                    if item.path in paths:
                        protected[item.path] = "inUse"
            except psutil.NoSuchProcess:
                continue
            except (psutil.AccessDenied, OSError):
                return dict.fromkeys(paths, "unverified") | protected
        return protected

    def _tracked(self, root: Path) -> set[str]:
        if not any(
            (directory / ".git").exists() for directory in (root, *root.parents)
        ):
            return set()
        tracked = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-c",
                "core.fsmonitor=false",
                "ls-files",
                "-z",
                "--",
                ".ruff_cache",
            ],
            cwd=root,
            check=True,
            timeout=5,
            capture_output=True,
        )
        return {
            str(root / os.fsdecode(name))
            for name in tracked.stdout.split(b"\0")
            if name
        }

    def _remove_file(self, root: Path, path: Path, record: dict) -> None:
        descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if not os.path.samestat(os.fstat(descriptor), path.parent.stat()):
                raise ValueError("Directory changed")
            if self._inspect(path, record["kind"], root) != record:
                raise ValueError("File changed")
            os.unlink(path.name, dir_fd=descriptor)
        finally:
            os.close(descriptor)

    def _inspect(self, path: Path, kind: str, root: Path) -> dict | None:
        info = path.lstat()
        directory = kind == "temp" and stat.S_ISDIR(info.st_mode)
        if not directory and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            return None
        if path.resolve() != path:
            return None
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            return None
        if kind == "logs" and not path.name.endswith((".log", ".log.1")):
            return None
        if kind == "state" and not path.name.endswith("-results.json"):
            return None
        signature = (
            str(path),
            info.st_dev,
            info.st_ino,
            info.st_mtime_ns,
            info.st_ctime_ns,
            info.st_size,
        )
        reason = None
        if not hasattr(os, "getuid"):
            reason = "ownership"
        elif not self._eligible(path, kind, root):
            reason = "protected"
        elif time.time() - info.st_mtime <= 7 * 86400:
            reason = "recent"
        return {
            "id": hashlib.sha256(repr(signature).encode()).hexdigest(),
            "path": str(path),
            "kind": "directory" if directory else kind,
            "size": info.st_size,
            "modified": info.st_mtime,
            "eligible": reason is None,
            "reason": reason,
            "readable": kind in {"build", "logs"}
            and path.suffix in {".log", ".txt", ".xml", ".css", ".js", ".html"}
            and info.st_size <= 131072,
        }

    def _eligible(self, path: Path, kind: str, root: Path) -> bool:
        if kind == "logs":
            return path.parent == HARNESS_ROOT / "ui" and bool(
                self.LOG.fullmatch(path.name)
            )
        if kind == "cache" and self.CACHE.fullmatch(path.relative_to(root).as_posix()):
            marker = root / ".ruff_cache" / "CACHEDIR.TAG"
            return (
                marker.resolve() == marker
                and marker.is_file()
                and marker.stat().st_size < 4096
                and marker.read_bytes().startswith(
                    b"Signature: 8a477f597d28d172789f06886806bc55"
                )
            )
        return False
