from pathlib import Path

from codex_harness.agent.conversations.app_server import AppServer


class Skills:
    def __init__(self, server: AppServer) -> None:
        self.server = server

    async def configure(self, root: Path | None, path: str, enabled: bool) -> dict:
        catalog = await self.catalog(root, refresh=True)
        if not any(skill["path"] == path for skill in catalog["skills"]):
            raise ValueError("Select a skill from the current Codex catalog")
        result = await self.server.call(
            "skills/config/write", path=path, enabled=enabled
        )
        return {"enabled": result["effectiveEnabled"]}

    async def attach(self, root: Path, content: list[dict], paths: list[str]) -> None:
        if not paths:
            return
        catalog = await self.catalog(root, refresh=True)
        skills = {
            skill["path"]: skill for skill in catalog["skills"] if skill["enabled"]
        }
        selected = []
        for path in dict.fromkeys(paths):
            if path not in skills:
                raise ValueError(
                    "A selected skill is unavailable or disabled. Refresh the skill list."
                )
            skill = skills[path]
            selected.append({"type": "skill", "name": skill["name"], "path": path})
        text = content[0]["text"]
        tokens = set(text.split())
        names = ["$" + skill["name"] for skill in selected]
        missing = [name for name in names if name not in tokens]
        if missing:
            content[0]["text"] = " ".join(missing) + "\n" + text
        content.extend(selected)

    async def catalog(self, root: Path | None, *, refresh: bool = False) -> dict:
        await self.server.connect()
        response = await self.server.call(
            "skills/list", cwds=[str(root)] if root else [], forceReload=refresh
        )
        entries = response["data"]
        if root is not None:
            entries = [entry for entry in entries if Path(entry["cwd"]) == root]
        return {
            "skills": [skill for entry in entries for skill in entry["skills"]],
            "errors": [error for entry in entries for error in entry.get("errors", [])],
        }
