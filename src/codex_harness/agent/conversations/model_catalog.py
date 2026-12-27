from pathlib import Path

from codex_harness.orchestration.model_choice import ModelChoice

from .app_server import AppServer


class ModelCatalog:
    def __init__(self, server: AppServer) -> None:
        self.server = server
        self.models: dict[str, dict] = {}
        self.modes: list[str] = []

    async def defaults(self, root: Path | None) -> dict:
        await self.load()
        result = await self.server.call(
            "config/read", cwd=str(root) if root else None, includeLayers=False
        )
        config = result["config"]
        model = config.get("model")
        if not model:
            model = next(
                (item["model"] for item in self.models.values() if item["isDefault"]),
                "",
            )
        available = self.models.get(model, {})
        return {
            "model": model,
            "effort": config.get("model_reasoning_effort")
            or available.get("defaultReasoningEffort", ""),
        }

    async def load(self) -> None:
        if self.models:
            return
        page = await self.server.call("model/list")
        models = list(page["data"])
        seen: set[str] = set()
        while cursor := page.get("nextCursor"):
            if cursor in seen:
                raise RuntimeError("Codex returned a repeated model cursor")
            seen.add(cursor)
            page = await self.server.call("model/list", cursor=cursor)
            models.extend(page["data"])
        modes = await self.server.optional("collaborationMode/list")
        self.models = {m["model"]: m for m in models if not m.get("hidden")}
        self.modes = [
            m["mode"] for m in modes.get("data", []) if m["mode"] in ("default", "plan")
        ]

    def current(self, model: str, effort: str) -> ModelChoice:
        entry = self.models.get(model, {})
        return ModelChoice(model, effort or entry.get("defaultReasoningEffort", ""))

    def settings(self, model: str, effort: str, mode: str) -> dict:
        if model not in self.models:
            raise ValueError("Select an available model")
        levels = self.models[model]["supportedReasoningEfforts"]
        if effort and not any(level["reasoningEffort"] == effort for level in levels):
            raise ValueError("Unsupported reasoning effort")
        if mode in self.modes:
            return {
                "collaborationMode": {
                    "mode": mode,
                    "settings": {
                        "model": model,
                        "reasoning_effort": effort or None,
                        "developer_instructions": None,
                    },
                }
            }
        if mode != "default":
            raise ValueError("Mode unavailable")
        return {"model": model, "effort": effort or None}
