import re

from .app_server import AppServer


class ConnectedApps:
    def __init__(self, server: AppServer) -> None:
        self.server = server

    async def attach(self, thread: str, content: list[dict], ids: list[str]) -> None:
        if not ids:
            return
        apps = {app["id"]: app for app in await self.catalog(thread)}
        words = set(content[0]["text"].split())
        for key in dict.fromkeys(ids):
            app = apps.get(key)
            if not app or "$" + app["slug"] not in words:
                raise ValueError("Select an available Codex app from the current chat")
            content.append(
                {"type": "mention", "name": app["name"], "path": "app://" + key}
            )

    async def catalog(self, thread: str | None) -> list[dict]:
        apps = []
        cursor = None
        while True:
            result = await self.server.call(
                "app/list", threadId=thread, cursor=cursor, limit=100
            )
            for app in result["data"]:
                if app.get("isAccessible") and app.get("isEnabled", True):
                    slug = re.sub(r"[^\w-]+", "-", app["name"].lower()).strip("-")
                    if slug:
                        apps.append(
                            {"id": app["id"], "name": app["name"], "slug": slug}
                        )
            cursor = result.get("nextCursor")
            if not cursor:
                return apps
