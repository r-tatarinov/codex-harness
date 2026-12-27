from litestar import Router
from litestar.di import Provide

from codex_harness.api.dependencies import (
    agent,
    browser_session,
    catalog,
    current,
    desktop_launcher,
    exclusive,
    panel_browser,
    panel_control,
    panel_startup,
    workspace,
)
from codex_harness.api.local_requests import LocalRequests
from codex_harness.api.routers.account.account_router import AccountRouter
from codex_harness.api.routers.agent.agent_router import AgentRouter
from codex_harness.api.routers.agent.memory_router import MemoryRouter
from codex_harness.api.routers.agent.threads_router import ThreadsRouter
from codex_harness.api.routers.agent.turns_router import TurnsRouter
from codex_harness.api.routers.application.app_window_router import AppWindowRouter
from codex_harness.api.routers.mcp.mcp_router import McpRouter
from codex_harness.api.routers.orchestration.orchestration_router import (
    OrchestrationRouter,
)
from codex_harness.api.routers.permissions.permissions_router import PermissionsRouter
from codex_harness.api.routers.resources.resources_router import ResourcesRouter
from codex_harness.api.routers.review.review_router import ReviewRouter
from codex_harness.api.routers.skills.skills_router import SkillsRouter
from codex_harness.api.routers.usage.usage_router import UsageRouter
from codex_harness.workspace.tool_environment import ToolEnvironment

from .analyzers import AnalyzersRouter
from .application import (
    ApplicationRouter,
    LauncherRouter,
    OpenApplicationRouter,
    StartupRouter,
    StopApplicationRouter,
)
from .diagnostics import CheckFilesRouter, DiagnosticsRouter, RunDiagnosticsRouter
from .hooks import HooksRouter
from .installation import (
    InstallationApplyRouter,
    InstallationDiscardRouter,
    InstallationPreviewRouter,
    InstallationStatusRouter,
)
from .policy import PolicyRouter
from .projects import CurrentProjectRouter, ProjectsRouter, SelectProjectRouter
from .rules import ProfilesRouter, RulesRouter
from .session import SessionRouter


def includes_routes(local: LocalRequests) -> Router:
    return Router(
        path="/",
        route_handlers=[
            AccountRouter,
            UsageRouter,
            ResourcesRouter,
            ReviewRouter,
            SessionRouter,
            AgentRouter,
            OrchestrationRouter,
            PermissionsRouter,
            SkillsRouter,
            McpRouter,
            ThreadsRouter,
            TurnsRouter,
            MemoryRouter,
            ApplicationRouter,
            AppWindowRouter,
            OpenApplicationRouter,
            StopApplicationRouter,
            StartupRouter,
            LauncherRouter,
            ProjectsRouter,
            CurrentProjectRouter,
            SelectProjectRouter,
            InstallationStatusRouter,
            InstallationPreviewRouter,
            InstallationDiscardRouter,
            InstallationApplyRouter,
            AnalyzersRouter,
            ProfilesRouter,
            RulesRouter,
            HooksRouter,
            DiagnosticsRouter,
            RunDiagnosticsRouter,
            CheckFilesRouter,
            PolicyRouter,
        ],
        guards=[local.authorize],
        dependencies={
            "agent": Provide(agent, sync_to_thread=False),
            "browser": Provide(browser_session, sync_to_thread=False),
            "panel": Provide(panel_control, sync_to_thread=False),
            "panel_browser": Provide(panel_browser, sync_to_thread=True),
            "launcher": Provide(desktop_launcher, sync_to_thread=False),
            "startup": Provide(panel_startup, sync_to_thread=False),
            "space": Provide(workspace, sync_to_thread=False),
            "project": Provide(current, sync_to_thread=False),
            "locked": Provide(exclusive),
            "catalog": Provide(catalog, sync_to_thread=False),
            "tools": Provide(ToolEnvironment, sync_to_thread=True),
        },
    )
