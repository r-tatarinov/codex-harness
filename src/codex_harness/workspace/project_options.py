from pydantic import BaseModel, ConfigDict, JsonValue

from codex_harness.workspace.project_schema import Language, ProfileName, Timeout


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
