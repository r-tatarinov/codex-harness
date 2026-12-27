from dataclasses import dataclass, field

from .model_choice import ModelChoice
from .model_router import ModelRouter
from .orchestration_profile import PRIMARY, OrchestrationProfile


@dataclass
class ProfileSelection:
    profiles: dict[str, OrchestrationProfile]
    models: tuple[str, ...]
    choice: str = "codex"
    preferred: str = "medium"
    inherited: str = "codex"
    local: list[str] = field(default_factory=list)
    revision: str = ""
    warning: str = ""
    manual: ModelChoice | None = None
    original: ModelChoice | None = None
    last: ModelChoice | None = None

    @property
    def active(self) -> OrchestrationProfile | None:
        return self.profiles.get(self.selected)

    def layer(self, data: dict, *, global_scope: bool, chat: bool) -> None:
        self.inherited = self.selected
        self.local = []
        version = data.get("schema_version", 1)
        if type(version) is not int or version != 1:
            raise ValueError("Unsupported orchestration schema")
        if chat:
            self.manual = self._choice(data, "manual")
            self.original = self._choice(data, "original")
            self.last = self._choice(data, "last")
        else:
            self.add_profiles(data.get("profiles", {}))
        profile = data.get("profile", self.preferred)
        if not isinstance(profile, str):
            raise TypeError("Invalid orchestration profile identifier")
        if profile in self.profiles:
            self.preferred = profile
        enabled = data.get("enabled", False if global_scope else None)
        if enabled is None and not global_scope:
            self.choice = "inherit"
            return
        if type(enabled) is not bool:
            raise ValueError("Expected an orchestration enabled flag")
        self.warning = (
            "missingProfile" if enabled and profile not in self.profiles else ""
        )
        self.choice = profile if enabled and not self.warning else "codex"

    @property
    def selected(self) -> str:
        return self.inherited if self.choice == "inherit" else self.choice

    def replace_profiles(self, profiles: dict, router: ModelRouter) -> None:
        previous = {key: self.profiles.pop(key) for key in self.local}
        self.local = []
        self.add_profiles(profiles)
        for key in self.local:
            original = previous.get(key)
            for role, choice in self.profiles[key].roles.items():
                if not choice or (original and original.roles[role] == choice):
                    continue
                if router.match(choice, child=role not in PRIMARY) != choice:
                    raise ValueError(
                        f"{role}: choose an available model and reasoning level"
                    )

    def add_profiles(self, profiles: object) -> None:
        if not isinstance(profiles, dict) or len(profiles) > 64:
            raise ValueError("Invalid custom profiles")
        for key, data in profiles.items():
            if not self._valid_id(key) or key in self.profiles:
                raise ValueError("Invalid or reserved profile identifier")
            self.profiles[key] = OrchestrationProfile.parse(data)
            self.local.append(key)

    @staticmethod
    def _choice(data: dict, key: str) -> ModelChoice | None:
        return ModelChoice.parse(data[key], allow_default=True) if key in data else None

    @staticmethod
    def _valid_id(key: str) -> bool:
        return (
            key not in {"codex", "inherit", "__proto__", "constructor", "prototype"}
            and 1 <= len(key) <= 64
            and key.isascii()
            and all(c.isalnum() or c in "_-" for c in key)
        )
