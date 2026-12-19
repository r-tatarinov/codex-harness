from pydantic import BaseModel, ConfigDict

from codex_harness.workspace.project_options import ProjectOptions
from codex_harness.workspace.project_schema import PackageManager
from codex_harness.workspace.python_config import PythonConfig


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
