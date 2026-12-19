from pydantic import Field

from codex_harness.api.routers.agent.workspace_scope import WorkspaceScope


class Notes(WorkspaceScope):
    text: str | None = Field(default=None, max_length=16000)
