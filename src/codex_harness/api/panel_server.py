import socket
import sys
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Literal

import uvicorn

from codex_harness.agent.conversations.agent_events import AgentEvents
from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.desktop.panel_browser import PanelBrowser
from codex_harness.desktop.panel_client import PanelClient

from .application import create_app
from .browser_session import BrowserSession
from .panel_control import PanelControl


class PanelServer(uvicorn.Server):
    ATOMIC_FILE = AtomicFile
    BROWSER_SESSION = BrowserSession
    PANEL_BROWSER = PanelBrowser
    PANEL_CONTROL = PanelControl
    CLIENT = PanelClient

    def __init__(
        self,
        cwd: Path | None,
        mode: Literal["init", "ui", "global"],
        port: int,
    ) -> None:
        self.port = port
        self.browser = self.PANEL_BROWSER()
        self.session = self.BROWSER_SESSION(HARNESS_ROOT / "ui", port, mode)
        self.control = self.PANEL_CONTROL(self.session, self._stop)
        self._record = self.ATOMIC_FILE(self.session.directory / f"server-{port}.json")
        static = Path(__file__).with_name("static")
        if not (static / "index.html").is_file():
            raise RuntimeError(
                "Missing UI bundle. Install the release wheel with [pwa] or build frontend/ first."
            )
        app = create_app(cwd, self.session, static, self.control)
        self.events: AgentEvents = app.state.agent.events
        super().__init__(
            uvicorn.Config(
                app,
                access_log=False,
                proxy_headers=False,
                log_level="warning",
                loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto",
                host="127.0.0.1",
                port=port,
            )
        )

    def launch(
        self,
        *,
        no_browser: bool,
        background_child: bool = False,
        listener: socket.socket | None = None,
    ) -> int:
        inherited = listener is not None
        with listener or self._listen() as active:
            if not inherited:
                (self.session.directory / f"activation-{self.port}.json").unlink(
                    missing_ok=True
                )
            self._record.write_json(asdict(self.control.instance))
            try:
                if not background_child:
                    self._announce(no_browser)
                super().run(sockets=[active])
            finally:
                self._clear_record()
        if not inherited:
            client = self.CLIENT(self.port)
            if client.startup.enabled:
                client.listen()
        return 0

    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        self.events.close(self.control.stopping)
        await super().shutdown(sockets)

    def _listen(self) -> socket.socket:
        try:
            return socket.create_server(("127.0.0.1", self.port))
        except OSError as exc:
            raise RuntimeError(
                f"Cannot listen on 127.0.0.1:{self.port}. Stop the other server or choose --port ({exc})."
            ) from exc

    def _announce(self, no_browser: bool) -> None:
        url = self.session.launch_url()
        print(
            f"Codex Harness · http://{self.session.host}/ · Ctrl+C to stop", flush=True
        )
        if no_browser:
            print(f"Open this private link in a local browser: {url}", flush=True)
            return
        threading.Thread(target=self._open_browser, args=(url,), daemon=True).start()

    def _open_browser(self, url: str) -> None:
        if not self.browser.open(url):
            print(f"Open this private link in a local browser: {url}", flush=True)

    def _clear_record(self) -> None:
        if (
            self._record.path.exists()
            and self._record.read_json().get("identity")
            == self.control.instance.identity
        ):
            self._record.path.unlink()

    def _stop(self) -> None:
        self.should_exit = True
