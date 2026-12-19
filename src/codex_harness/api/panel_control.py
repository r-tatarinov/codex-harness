import secrets
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal

from litestar.exceptions import HTTPException

from codex_harness import __version__
from codex_harness.desktop.panel_instance import PanelInstance
from codex_harness.desktop.panel_status import PanelStatus
from codex_harness.workspace.workspace import Workspace

from .browser_session import BrowserSession


class PanelControl:
    def __init__(
        self, browser: BrowserSession, shutdown: Callable[[], None] | None = None
    ) -> None:
        self.browser = browser
        self.instance = PanelInstance(
            browser.port,
            secrets.token_urlsafe(32),
            secrets.token_urlsafe(32),
        )
        self._shutdown = shutdown
        self.stopping = False

    def authorized(self, headers: Mapping[str, str]) -> bool:
        return secrets.compare_digest(
            headers.get("x-harness-control", "").encode(), self.instance.token.encode()
        ) and secrets.compare_digest(
            headers.get("x-harness-instance", "").encode(),
            self.instance.identity.encode(),
        )

    def status(self) -> PanelStatus:
        return {
            "version": __version__,
            "port": self.instance.port,
            "identity": self.instance.identity,
            "stopping": self.stopping,
        }

    def open(
        self,
        space: Workspace,
        cwd: Path | None,
        mode: Literal["init", "ui", "global"] = "ui",
    ) -> str:
        with space.idle():
            if self.stopping:
                raise HTTPException(status_code=409, detail="Panel is stopping")
            if mode == "global":
                space.activate(space.open_workspace("global"))
            elif cwd is not None:
                space.open_local(cwd)
            self.browser.mode = mode
            return self.browser.launch_url()

    def stop(self, space: Workspace) -> None:
        with space.idle():
            if self._shutdown is None:
                raise HTTPException(status_code=409, detail="No running panel server")
            self.stopping = True

    def finish_stop(self) -> None:
        if self._shutdown is not None:
            self._shutdown()
