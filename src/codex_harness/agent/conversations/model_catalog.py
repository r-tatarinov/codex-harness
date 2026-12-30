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
        config = await self.config(root)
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
            "serviceTier": config.get("service_tier"),
            "fastEnabled": self._fast_enabled(config),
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

    async def settings(
        self, model: str, effort: str, mode: str, root: Path, speed: str | None
    ) -> dict:
        settings = self._model_settings(model, effort, mode)
        if speed is not None:
            settings["serviceTier"] = await self._service_tier(model, root, speed)
        return settings

    async def _service_tier(self, model: str, root: Path, speed: str) -> str | None:
        if speed == "standard":
            return None
        config = await self.config(root)
        if speed == "inherit":
            tier: str | None = config.get("service_tier") or self.models[model].get(
                "defaultServiceTier"
            )
            if tier not in {"priority", "fast"}:
                return tier
        if self._fast_enabled(config) and self.supports_fast(model):
            return "fast"
        if speed == "inherit":
            return None
        raise ValueError(
            "Fast mode is unavailable for this model or Codex configuration"
        )

    def supports_fast(self, model: str) -> bool:
        entry = self.models[model]
        tiers = entry.get("serviceTiers")
        if tiers:
            return any(tier["id"] in {"priority", "fast"} for tier in tiers)
        return "fast" in entry.get("additionalSpeedTiers", [])

    async def config(self, root: Path | None) -> dict:
        result = await self.server.call(
            "config/read", cwd=str(root) if root else None, includeLayers=False
        )
        return result["config"]

    def _model_settings(self, model: str, effort: str, mode: str) -> dict:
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

    @staticmethod
    def _fast_enabled(config: dict) -> bool:
        return (config.get("features") or {}).get("fast_mode") is not False
