from pydantic import Field

from codex_harness.api.routers.agent.workspace_scope import WorkspaceScope


class StorageSelection(WorkspaceScope):
    keys: list[str] = Field(min_length=1, max_length=2500)
