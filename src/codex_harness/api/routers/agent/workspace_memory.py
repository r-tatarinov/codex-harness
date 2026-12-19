from codex_harness.api.routers.agent.workspace_scope import WorkspaceScope


class WorkspaceMemory(WorkspaceScope):
    enabled: bool | None = None
