from litestar import Router
from litestar.di import Provide

from ..dependencies import (
    browser_session,
    catalog,
    current,
    desktop_launcher,
    exclusive,
    panel_control,
    panel_startup,
    workspace,
)
from ..environment import ToolEnvironment
from ..security import LocalRequests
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
            SessionRouter,
            ApplicationRouter,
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
            "browser": Provide(browser_session, sync_to_thread=False),
            "panel": Provide(panel_control, sync_to_thread=False),
            "launcher": Provide(desktop_launcher, sync_to_thread=False),
            "startup": Provide(panel_startup, sync_to_thread=False),
            "space": Provide(workspace, sync_to_thread=False),
            "project": Provide(current, sync_to_thread=False),
            "locked": Provide(exclusive),
            "catalog": Provide(catalog, sync_to_thread=False),
            "tools": Provide(ToolEnvironment, sync_to_thread=True),
        },
    )
