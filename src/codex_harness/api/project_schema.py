import hashlib
from pathlib import Path
from typing import Annotated, ClassVar, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    JsonValue,
    StrictBool,
    TypeAdapter,
)

from ..checks.analyzers.catalog import CONFIGURATIONS
from ..checks.config.validation import ConfigurationValidator

ExplicitConsent = Annotated[
    Literal[True], BeforeValidator(TypeAdapter(StrictBool).validate_python)
]
PackageManager = Literal["npm", "pnpm", "yarn"]
ProfileName = Literal["strict", "recommended", "custom"]
Language = Literal["python", "javascript", "typescript", "vue", "nuxt"]
Timeout = Annotated[int, Field(gt=0, le=2_147_483)]


class ProjectOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    languages: list[Language]
    analyzers: list[str]
    profile: ProfileName
    exclude: list[str]
    policy_files: list[str]
    prepare_nuxt: bool
    file_timeout: Timeout
    project_timeout: Timeout
    stop_attempts: int
    rules: dict[str, JsonValue]
    limits: dict[str, int]


class PythonTool(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool
    use_project_config: bool
    timeout_seconds: Timeout
    plugins: list[str] | None = None
    rules: dict[str, list[str]] | None = None
    limits: dict[str, int] | None = None
    options: dict[str, str | int | bool | list[str]] | None = None


class Verification(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    max_attempts: int


class PythonConfig(BaseModel):
    validator: ClassVar[ConfigurationValidator] = ConfigurationValidator(CONFIGURATIONS)
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal[1]
    verification: Verification
    tools: dict[str, PythonTool]

    def validated_values(self) -> dict:
        raw = self.model_dump(exclude_none=True)
        self.validator.validate(raw)
        return raw


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: str
    global_scope: bool = False
    language_overrides: dict[str, bool] | None = None
    settings: ProjectOptions
    python: PythonConfig
    install_deps: bool = False
    package_manager: PackageManager | None = None
    disable: bool = False


class ProjectRef(BaseModel):
    id: str
    name: str
    root: str

    @classmethod
    def from_root(cls, root: Path) -> "ProjectRef":
        path = str(root)
        return cls(
            id=hashlib.sha256(path.encode()).hexdigest(),
            name=root.name or path,
            root=path,
        )
