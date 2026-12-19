import socket
import sys

from codex_harness.api.panel_server import PanelServer


def backend() -> None:
    port = int(sys.argv[1])
    if sys.platform == "win32":
        listener = socket.fromshare(sys.stdin.buffer.read())
    else:
        listener = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM,
            socket.IPPROTO_TCP,
            fileno=int(sys.argv[2]),
        )
    panel = PanelServer(None, "ui", port)
    panel.launch(no_browser=True, background_child=True, listener=listener)
