import os
import stat
import subprocess
from pathlib import Path


class WorkingTree:
    BLOCKED = frozenset(
        {
            ".git",
            ".codex",
            ".ssh",
            ".env",
            ".npmrc",
            "auth.json",
            ".aws",
            ".gnupg",
            ".netrc",
        }
    )

    def __init__(self, root: Path) -> None:
        self.root = root

    def patches(self, turn: str, changes: list[dict]) -> list[dict]:
        files = []
        for change in changes:
            kind = change["kind"]
            moved = kind.get("move_path") or kind.get("movePath")
            original = self._relative(change["path"])
            target = self._relative(moved) if moved else original
            if not self.allowed(original) or (moved and not self.allowed(target)):
                continue
            files.append(
                {
                    "path": target,
                    "kind": "rename" if moved else kind["type"],
                    "old": original if moved else None,
                    "patch": change["diff"][:2000000],
                    "turn": turn,
                }
            )
        return files

    def _relative(self, name: str) -> str:
        path = Path(name)
        return (
            str(path.relative_to(self.root)) if path.is_relative_to(self.root) else name
        )

    def summary(self) -> list[dict]:
        files = self.changes()
        if not files or all(item["kind"] == "add" for item in files):
            return files
        stats = self.git(
            "diff",
            "--relative",
            "--numstat",
            "-z",
            "--no-renames",
            "--no-ext-diff",
            "--no-textconv",
            "HEAD",
            "--",
            ".",
        )
        counts = {}
        for line in stats.split("\0"):
            if line:
                added, removed, path = line.split("\t", 2)
                if added.isdecimal():
                    counts[path] = f"+{added} −{removed}"
        for item in files:
            if not item["old"]:
                item["count"] = counts.get(item["path"])
        return files

    def diff(self, path: str) -> dict:
        entry = next((x for x in self.changes() if x["path"] == path), None)
        if not entry:
            raise ValueError("Change no longer present")
        result = self.preview(path)
        if entry["kind"] == "add":
            return result | {"patch": result["content"]}
        if entry["kind"] == "delete":
            return result | {
                "patch": self.git(
                    "show", "--no-textconv", "--no-ext-diff", "HEAD:./" + path
                )
            }
        names = [path]
        if entry["old"]:
            names.append(entry["old"])
        patch = self.git(
            "diff",
            "--relative",
            "--no-ext-diff",
            "--no-textconv",
            "--no-color",
            "HEAD",
            "--",
            *names,
        )
        return result | {"patch": patch}

    def changes(self) -> list[dict]:
        entries = iter(
            self.git(
                "status",
                "--porcelain=v1",
                "-z",
                "--untracked-files=all",
                "--ignore-submodules=all",
                "--",
                ".",
            ).split("\0")
        )
        prefix = self.git("rev-parse", "--show-prefix").rstrip("\n")
        files: list[dict] = []
        for entry in entries:
            if not entry:
                continue
            code = entry[:2]
            old = next(entries, None) if "R" in code or "C" in code else None
            path = self._git_path(entry[3:], prefix)
            original = self._git_path(old, prefix) if old else None
            if not path or (old and not original):
                continue
            files.append(
                {
                    "path": path,
                    "kind": self._kind(code),
                    "old": original,
                    "patch": "",
                    "turn": "",
                }
            )
        return files

    def git(self, *args: str) -> str:
        result = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-c",
                "core.fsmonitor=false",
                "--literal-pathspecs",
                *args,
            ],
            cwd=self.root,
            capture_output=True,
            timeout=8,
            check=False,
        )
        if result.returncode:
            raise ValueError("Git working tree unavailable")
        if len(result.stdout) > 8_000_000:
            raise ValueError("Git output exceeds preview limit")
        return result.stdout.decode("utf-8", errors="replace")

    def _git_path(self, name: str, prefix: str) -> str | None:
        if not name.startswith(prefix):
            return None
        path = name.removeprefix(prefix)
        return path if self.allowed(path) else None

    def _kind(self, code: str) -> str:
        if "R" in code:
            return "rename"
        if "D" in code:
            return "delete"
        return "add" if code == "??" or "A" in code else "update"

    def preview(self, path: str) -> dict:
        if not self.allowed(path):
            raise ValueError("Unsupported file")
        file = self.root / path
        if file.resolve() != file:
            raise ValueError("Path outside workspace or symbolic link")
        try:
            info = file.lstat()
        except FileNotFoundError:
            return {"content": ""}
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_size > 2_000_000
            or info.st_nlink > 1
        ):
            raise ValueError("Preview requires a regular text file under 2 MB")
        with file.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                raise ValueError("File changed during preview")
            data = stream.read(2_000_001)
        if b"\x00" in data or len(data) > 2_000_000:
            raise ValueError("Binary or oversized preview unavailable")
        return {"content": data.decode("utf-8")}

    def allowed(self, name: str) -> bool:
        relative = Path(name.casefold())
        return (
            bool(relative.parts)
            and not relative.anchor
            and ".." not in relative.parts
            and not self.BLOCKED.intersection(relative.parts)
            and not relative.name.startswith(".env.")
            and relative.suffix not in {".pem", ".key", ".p12"}
        )
