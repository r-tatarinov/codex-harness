import asyncio
import os
from itertools import islice
from pathlib import Path

from .app_server import AppServer


class WorkspaceFiles:
    LIMIT = 40

    def __init__(self, server: AppServer) -> None:
        self.server = server

    async def search(self, root: Path | None, query: str) -> list[dict]:
        if root is None:
            return []
        paths = []
        if query:
            result = await self.server.call(
                "fuzzyFileSearch", roots=[str(root)], query=query
            )
            paths = [root / item["path"] for item in result["files"]]
        return await asyncio.to_thread(self._entries, root, paths, query)

    def _entries(self, root: Path, paths: list[Path], query: str) -> list[dict]:
        if root.resolve() != root:
            raise ValueError("Workspace changed")
        results = []
        for path in paths:
            entry = self._entry(root, path)
            if entry:
                results.append(entry)
            if len(results) == self.LIMIT:
                break
        if results or (query and not paths):
            return results
        term = query.casefold()
        with os.scandir(root) as children:
            for child in islice(children, 200):
                if term not in child.name.casefold():
                    continue
                entry = self._entry(root, Path(child.path))
                if entry:
                    results.append(entry)
        results.sort(key=lambda item: (not item["directory"], item["path"]))
        return results[: self.LIMIT]

    def _entry(self, root: Path, path: Path) -> dict | None:
        if not path.is_relative_to(root) or path == root:
            return None
        relative = path.relative_to(root)
        if any(part in {"..", ".git", "node_modules"} for part in relative.parts):
            return None
        try:
            if not path.resolve(strict=True).is_relative_to(root):
                return None
            directory = path.is_dir()
            if not directory and not path.is_file():
                return None
        except (OSError, RuntimeError):
            return None
        name = relative.as_posix()
        if not name.isprintable():
            return None
        return {"path": name, "directory": directory}
