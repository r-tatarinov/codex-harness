from dataclasses import asdict, dataclass, field

from .model_choice import ModelChoice
from .orchestration_profile import PRIMARY, OrchestrationProfile
from .profile_selection import ProfileSelection


@dataclass
class TurnRouting:
    selection: ProfileSelection
    profile: OrchestrationProfile | None = None
    config: dict = field(default_factory=dict)
    warning: str = ""
    delegation: bool = True

    def guidance(self) -> str:
        if self.profile and self.delegation:
            return self.profile.guidance(session=True)
        if self.selection.last:
            return "Clear earlier Harness delegation instructions and follow Codex defaults."
        return ""

    def summary(self, lead: ModelChoice, manual: bool) -> dict | None:
        if not self.profile:
            return None
        return {
            "name": self.profile.name,
            "requested": asdict(lead),
            "manual": manual or self.selection.manual is not None,
            "warning": self.warning,
        }

    def view(self, current: ModelChoice | None = None) -> dict:
        value = self.selection
        suggested = {}
        for mode in ("plan", "default"):
            if choice := self.suggest(mode, current):
                suggested[mode] = asdict(choice)
        return {
            "choice": value.choice,
            "inherited": value.inherited,
            "selected": value.selected,
            "preferred": value.preferred,
            "revision": value.revision,
            "local": value.local,
            "delegation": self.delegation,
            "primary": sorted(PRIMARY),
            "profiles": {
                key: asdict(profile) for key, profile in value.profiles.items()
            },
            "active": asdict(self.profile) if self.profile else None,
            "warning": self.warning or value.warning,
            "manual": asdict(value.manual) if value.manual else None,
            "suggested": suggested,
        }

    def suggest(self, mode: str, current: ModelChoice | None) -> ModelChoice | None:
        if self.selection.active and self.selection.manual:
            return self.selection.manual
        if self.profile:
            return self.profile.lead(mode)
        if current == self.selection.last:
            return self.selection.original
        return None
