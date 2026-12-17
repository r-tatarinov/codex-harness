import importlib
import socket
import sys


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
    server = importlib.import_module("codex_harness.api.server")
    panel = server.PanelServer(None, "ui", port)
    panel.launch(no_browser=True, background_child=True, listener=listener)
