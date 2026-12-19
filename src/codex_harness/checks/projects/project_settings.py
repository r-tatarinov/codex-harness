from collections.abc import Collection
from dataclasses import asdict, dataclass, field
from pathlib import Path

from codex_harness.checks.config.parsing import positive_integer

LIST_FIELDS = ("languages", "analyzers", "exclude", "policy_files")
LANGUAGES = ("python", "javascript", "typescript", "vue", "nuxt")

SCRIPT_SUFFIXES = {
    "javascript": frozenset({".js", ".jsx", ".mjs", ".cjs"}),
    "typescript": frozenset({".ts", ".tsx", ".mts", ".cts"}),
    "vue": frozenset({".vue"}),
}

SCRIPT_LANGUAGES = LANGUAGES[1:]

FRONTEND_INPUT_SUFFIXES = frozenset[str]().union(*SCRIPT_SUFFIXES.values()) | frozenset(
    {".json", ".jsonc", ".css", ".scss", ".less", ".html", ".md", ".yaml", ".yml"}
)

TOOL_LANGUAGES = {
    "eslint": SCRIPT_LANGUAGES,
    "prettier": SCRIPT_LANGUAGES,
    "tsc": ("typescript",),
    "vue-tsc": ("vue", "nuxt"),
}

LEGACY_POLICY_VERSIONS = ("0.2.0", "0.2.1", "0.3.0", "0.3.1", "0.3.2", "0.3.3")
PYTHON_ANALYZERS = ("ruff", "flake8", "pylint", "black", "mypy")
FRONTEND_ANALYZERS = ("eslint", "prettier", "tsc", "vue-tsc")
RECOMMENDED_ANALYZERS = ("ruff", "flake8", *FRONTEND_ANALYZERS)

METRIC_LIMITS = (
    "max-lines-per-function",
    "complexity",
    "max-statements",
    "max-depth",
    "max-params",
    "max-nested-callbacks",
    "sonarjs/cognitive-complexity",
)


@dataclass(frozen=True)
class ProjectSettings:
    root: str
    profile: str = "strict"
    languages: tuple[str, ...] = ("python",)
    analyzers: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    policy_files: tuple[str, ...] = ()
    prepare_nuxt: bool = False
    file_timeout: int = 30
    project_timeout: int = 120
    stop_attempts: int = 3
    rules: dict = field(default_factory=dict)
    limits: dict[str, int] = field(default_factory=dict)

    @property
    def path(self) -> Path:
        return Path(self.root)

    @property
    def prepares_nuxt(self) -> bool:
        return self.allows_nuxt_preparation and (
            not {"tsc", "vue-tsc"}.isdisjoint(self.frontend_analyzers)
        )

    @property
    def frontend_analyzers(self) -> tuple[str, ...]:
        return tuple(
            name for name in self.active_analyzers if name in FRONTEND_ANALYZERS
        )

    @property
    def active_analyzers(self) -> tuple[str, ...]:
        return self.selected_analyzers(
            self.languages, self.analyzers, global_scope=True
        )

    @property
    def allows_nuxt_preparation(self) -> bool:
        return self.prepare_nuxt and "nuxt" in self.languages

    def values(self) -> dict:
        values = asdict(self)
        values.pop("root")
        for key in LIST_FIELDS:
            values[key] = list(values[key])
        return values

    def validate(self, *, global_scope: bool = False) -> None:
        if self.profile not in {"strict", "recommended", "custom"}:
            raise ValueError("Unknown profile")
        if set(self.languages).difference(LANGUAGES):
            raise ValueError("Unknown language")
        supported = {*PYTHON_ANALYZERS, *FRONTEND_ANALYZERS}
        if set(self.analyzers) - supported:
            raise ValueError("Unknown analyzer")
        if global_scope:
            self._validate_global()
        elif "tsc" in self.analyzers and "vue-tsc" in self.analyzers:
            raise ValueError("Select tsc or vue-tsc, not both")
        self._validate_rules()

    def _validate_global(self) -> None:
        if not self.languages or not self.analyzers:
            raise ValueError("Select at least one global language and analyzer")
        if self.prepare_nuxt or self.policy_files:
            raise ValueError("Nuxt preparation and policy files require project setup")

    def _validate_rules(self) -> None:
        if not isinstance(self.rules, dict) or not isinstance(self.limits, dict):
            raise TypeError("rules and limits must be tables")
        for name, value in self.limits.items():
            if name not in METRIC_LIMITS:
                raise ValueError(f"Unknown metric limit: {name}")
            positive_integer(value, f"limits.{name}")
        if self.rules and self.profile != "custom":
            raise ValueError("Rule overrides require the custom profile")

    @staticmethod
    def selected_analyzers(
        languages: Collection[str],
        pool: Collection[str] = RECOMMENDED_ANALYZERS,
        *,
        global_scope: bool = False,
    ) -> tuple[str, ...]:
        stack = set(languages)
        if not global_scope and stack.intersection(TOOL_LANGUAGES["vue-tsc"]):
            stack.discard("typescript")
        return tuple(
            name
            for name in pool
            if not stack.isdisjoint(TOOL_LANGUAGES.get(name, ("python",)))
        )
