from litestar import Router
from litestar.di import Provide

from ..dependencies import (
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
from ..environment import ToolEnvironment
from ..security import LocalRequests
from .account.router import AccountRouter
from .agent.router import AgentRouter, MemoryRouter, ThreadsRouter, TurnsRouter
from .analyzers import AnalyzersRouter
from .application import (
    ApplicationRouter,
    LauncherRouter,
    OpenApplicationRouter,
    StartupRouter,
    StopApplicationRouter,
)
from .application.router import AppWindowRouter
from .diagnostics import CheckFilesRouter, DiagnosticsRouter, RunDiagnosticsRouter
from .hooks import HooksRouter
from .installation import (
    InstallationApplyRouter,
    InstallationDiscardRouter,
    InstallationPreviewRouter,
    InstallationStatusRouter,
)
from .mcp.router import McpRouter
from .permissions.router import PermissionsRouter
from .policy import PolicyRouter
from .projects import CurrentProjectRouter, ProjectsRouter, SelectProjectRouter
from .resources.router import ResourcesRouter
from .review.router import ReviewRouter
from .rules import ProfilesRouter, RulesRouter
from .session import SessionRouter
from .skills.router import SkillsRouter
from .usage.router import UsageRouter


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
