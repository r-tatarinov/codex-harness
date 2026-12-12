from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    JsonValue,
    StrictBool,
    TypeAdapter,
)

from ..installation_schema import InstructionAction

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
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal[1]
    verification: Verification
    tools: dict[str, PythonTool]


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: str
    global_scope: bool = False
    settings: ProjectOptions
    python: PythonConfig
    install_deps: bool = False
    instructions: InstructionAction = "keep"
    package_manager: PackageManager | None = None
    disable: bool = False


class ProjectRef(BaseModel):
    id: str
    name: str
    root: str
