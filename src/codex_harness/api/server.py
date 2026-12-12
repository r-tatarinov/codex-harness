import socket
import threading
import webbrowser
from pathlib import Path
from typing import Literal

import uvicorn

from ..checks.config import HARNESS_ROOT
from ..checks.projects.files import ProjectLocator
from .access import BrowserSession
from .application import create_app


def serve(
    cwd: Path, mode: Literal["init", "ui", "global"], port: int, no_browser: bool
) -> int:
    root = ProjectLocator(HARNESS_ROOT).find(cwd) or cwd
    static = Path(__file__).with_name("static")
    if not (static / "index.html").is_file():
        raise RuntimeError(
            "Missing UI bundle. Install the release wheel with [pwa] or run "
            "npm ci and npm run build in frontend/ before building the package."
        )
    with listen(port) as listener:
        session = BrowserSession(HARNESS_ROOT / "ui", port, mode)
        app = create_app(root, session, static)
        announce(session, no_browser)
        config = uvicorn.Config(
            app,
            access_log=False,
            proxy_headers=False,
            log_level="warning",
            host="127.0.0.1",
            port=port,
        )
        uvicorn.Server(config).run(sockets=[listener])
    return 0


def listen(port: int) -> socket.socket:
    try:
        return socket.create_server(("127.0.0.1", port))
    except OSError as exc:
        raise RuntimeError(
            f"Cannot listen on 127.0.0.1:{port}. Close the other server "
            f"or select another --port ({exc})."
        ) from exc


def announce(session: BrowserSession, no_browser: bool) -> None:
    url = f"http://{session.host}/index.html#/?token={session.token}"
    print(f"Codex Harness · http://{session.host}/ · Ctrl+C to stop", flush=True)
    if no_browser:
        print(f"Open this private link in a local browser: {url}", flush=True)
        return
    threading.Thread(target=open_browser, args=(url,), daemon=True).start()


def open_browser(url: str) -> None:
    try:
        if webbrowser.open(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print(f"Open this private link in a local browser: {url}", flush=True)
