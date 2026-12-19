from pydantic import Field

from .workspace_scope import WorkspaceScope


class ChatScope(WorkspaceScope):
    thread: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")
