from pydantic import Field

from codex_harness.api.routers.agent.workspace_scope import WorkspaceScope


class PermissionScope(WorkspaceScope):
    thread: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")
