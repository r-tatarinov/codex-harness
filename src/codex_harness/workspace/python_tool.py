from pydantic import BaseModel, ConfigDict

from codex_harness.workspace.project_schema import Timeout


class PythonTool(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool
    use_project_config: bool
    timeout_seconds: Timeout
    plugins: list[str] | None = None
    rules: dict[str, list[str]] | None = None
    limits: dict[str, int] | None = None
    options: dict[str, str | int | bool | list[str]] | None = None
