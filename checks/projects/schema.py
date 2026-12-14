from dataclasses import dataclass, field
from pathlib import Path

LANGUAGES = ("python", "javascript", "typescript", "vue", "nuxt")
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
    def frontend_analyzers(self) -> tuple[str, ...]:
        return tuple(name for name in FRONTEND_ANALYZERS if name in self.analyzers)

    @property
    def allows_nuxt_preparation(self) -> bool:
        return self.prepare_nuxt and "nuxt" in self.languages

    @property
    def prepares_nuxt(self) -> bool:
        return self.allows_nuxt_preparation and not {"tsc", "vue-tsc"}.isdisjoint(
            self.analyzers
        )
