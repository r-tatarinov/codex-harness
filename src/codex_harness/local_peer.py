import os
import subprocess
import sys
from pathlib import Path

from .local_peer_values import linux_peer_uid, mac_peer_uid, windows_peer_script
from .ui_schema import WINDOWS_NO_WINDOW, WINDOWS_POWERSHELL


class LocalPeer:
    def __init__(self, port: int) -> None:
        self.port = port

    def same_user(self, client_port: int) -> bool:
        try:
            if os.name == "nt":
                result = subprocess.run(
                    [
                        str(Path(os.environ["SystemRoot"]) / WINDOWS_POWERSHELL),
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        windows_peer_script(client_port, self.port),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=5,
                    creationflags=WINDOWS_NO_WINDOW,
                )
                return result.stdout.strip() == "True"
            user = os.getuid()
            if user == 0:
                return False
            if sys.platform == "darwin":
                result = subprocess.run(
                    [
                        "/usr/sbin/lsof",
                        "-nP",
                        f"-iTCP:{client_port}",
                        "-sTCP:ESTABLISHED",
                        "-F",
                        "un",
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                owner = mac_peer_uid(result.stdout, client_port, self.port)
            else:
                owner = linux_peer_uid(
                    Path("/proc/net/tcp").read_text(), client_port, self.port
                )
            return owner == user
        except (OSError, ValueError, subprocess.SubprocessError):
            return False
