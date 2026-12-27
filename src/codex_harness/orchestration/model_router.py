from dataclasses import replace

from .model_choice import ModelChoice
from .orchestration_profile import PRIMARY, OrchestrationProfile


class ModelRouter:
    LEVELS = ("persistent", "ultra", "max", "xhigh", "high", "medium", "low", "minimal")

    def __init__(self, models: dict[str, dict], allowed: tuple[str, ...]) -> None:
        self.models = models
        self.allowed = allowed

    def resolve(self, profile: OrchestrationProfile) -> OrchestrationProfile | None:
        roles = {}
        for role, choice in profile.roles.items():
            roles[role] = (
                self.match(choice, child=role not in PRIMARY) if choice else None
            )
        if not roles["coordinator"]:
            return None
        return replace(profile, roles=roles)

    def match(self, choice: ModelChoice, *, child: bool = False) -> ModelChoice | None:
        candidates = dict.fromkeys((choice.model, *self.allowed))
        for name in candidates:
            entry = self.models.get(name)
            if not entry or (child and entry.get("multiAgentVersion") == "disabled"):
                continue
            efforts = {
                item["reasoningEffort"] for item in entry["supportedReasoningEfforts"]
            }
            if effort := self._effort(choice.effort, efforts):
                return ModelChoice(name, effort)
        return None

    def _effort(self, requested: str, efforts: set[str]) -> str | None:
        if requested in efforts:
            return requested
        if requested not in self.LEVELS:
            return None
        start = self.LEVELS.index(requested)
        for level in (*self.LEVELS[start + 1 :], *reversed(self.LEVELS[:start])):
            if level in efforts:
                return level
        return None
