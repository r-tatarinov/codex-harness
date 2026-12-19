import subprocess
from pathlib import Path

from litestar import Litestar, Request, Response
from litestar.datastructures import State
from litestar.exceptions import HTTPException, ValidationException
from litestar.plugins.pydantic import PydanticPlugin
from litestar.static_files import create_static_files_router
from pydantic import ValidationError

from codex_harness.agent.conversations.agent import Agent
from codex_harness.api.routers.routes import includes_routes
from codex_harness.api.routers.rules.rule_catalog import RuleCatalog
from codex_harness.checks.config import CONFIG_PATH, HARNESS_ROOT
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.projects.project_policy import ProjectPolicy
from codex_harness.desktop.local_peer import LocalPeer
from codex_harness.doctor.harness_doctor import HarnessDoctor
from codex_harness.doctor.installation_inspector import InstallationInspector
from codex_harness.installation.hook_registration import HookRegistration
from codex_harness.workspace.project_context import ProjectContext
from codex_harness.workspace.workspace import Workspace
from codex_harness.workspace.workspace_busy_error import WorkspaceBusyError

from .browser_session import BrowserSession
from .local_requests import LocalRequests
from .panel_control import PanelControl


def create_app(
    root: Path | None,
    session: BrowserSession,
    static: Path,
    control: PanelControl | None = None,
) -> Litestar:
    local = LocalRequests(session.host, LocalPeer(session.port))
    state = State(
        {
            "session": session,
            "panel": control or PanelControl(session),
            "catalog": RuleCatalog(),
            "workspace": Workspace(
                root,
                session.directory,
                open_project,
                global_scope=session.mode == "global",
                port=session.port,
            ),
        },
        deep_copy=False,
    )
    agent = Agent(state.workspace, session.directory)
    state.agent = agent
    return Litestar(
        on_shutdown=[agent.close],
        route_handlers=[
            includes_routes(local),
            create_static_files_router(path="/", directories=[static], html_mode=True),
        ],
        state=state,
        openapi_config=None,
        logging_config=None,
        plugins=[PydanticPlugin(validate_strict=True)],
        request_max_body_size=local.max_body_size,
        guards=[local.check],
        before_send=[local.secure_headers],
        exception_handlers={
            HTTPException: failure,
            ValueError: failure,
            KeyError: failure,
            TypeError: failure,
            OSError: failure,
            RuntimeError: failure,
            subprocess.SubprocessError: failure,
        },
    )


def open_project(root: Path) -> ProjectContext:
    policy = ProjectPolicy(root, HARNESS_ROOT)
    return ProjectContext(
        policy,
        HookRegistration(root, InstallationInspector().scripts()),
        ConfigurationLoader(CONFIG_PATH),
        HarnessDoctor(),
    )


def failure(request: Request, exc: Exception) -> Response[dict[str, str]]:
    status = 422
    match exc:
        case ValidationException():
            message = validation_message(exc)
        case WorkspaceBusyError():
            message, status = str(exc), 409
        case HTTPException():
            message, status = exc.detail, exc.status_code
        case ValidationError():
            error = exc.errors()[0]
            field = ".".join(map(str, error["loc"]))
            message = f"{field}: {error['msg']}"
        case KeyError():
            message = f"Missing configuration field: {exc}"
        case OSError() | RuntimeError() | subprocess.SubprocessError():
            message, status = str(exc), 400
        case _:
            message = str(exc)
    return Response(content={"detail": message}, status_code=status)


def validation_message(exc: ValidationException) -> str:
    if not isinstance(exc.extra, list) or not exc.extra:
        return "Invalid request"
    problem = exc.extra[0]
    if not isinstance(problem, dict):
        return "Invalid request"
    field = problem.get("key", "request")
    message = problem.get("message", "Invalid request")
    return f"{field}: {message}"
