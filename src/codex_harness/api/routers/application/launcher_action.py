from typing import Literal

from codex_harness.api.routers.application.application_action import ApplicationAction


class LauncherAction(ApplicationAction):
    action: Literal["install", "remove"]
