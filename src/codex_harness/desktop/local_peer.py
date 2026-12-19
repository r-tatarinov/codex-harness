import os
import subprocess
import sys
from pathlib import Path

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
                        self._windows_peer_script(client_port),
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
                owner = self._mac_peer_uid(result.stdout, client_port)
            else:
                owner = self._linux_peer_uid(
                    Path("/proc/net/tcp").read_text(), client_port
                )
            return owner == user
        except (OSError, ValueError, subprocess.SubprocessError):
            return False

    def _linux_peer_uid(self, text: str, client_port: int) -> int | None:
        local = f"0100007F:{client_port:04X}"
        remote = f"0100007F:{self.port:04X}"
        for line in text.splitlines()[1:]:
            fields = line.split()
            if len(fields) >= 8 and fields[1:4] == [local, remote, "01"]:
                return int(fields[7])
        return None

    def _mac_peer_uid(self, text: str, client_port: int) -> int | None:
        connection = f"n127.0.0.1:{client_port}->127.0.0.1:{self.port}"
        owner = None
        for line in text.splitlines():
            if line.startswith("p"):
                owner = None
            elif line.startswith("u"):
                owner = int(line[1:])
            elif line == connection:
                return owner
        return None

    def _windows_peer_script(self, client_port: int) -> str:
        return f"$ErrorActionPreference='Stop'; $connections=Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort {client_port} -RemoteAddress 127.0.0.1 -RemotePort {self.port} -State Established; $current=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value; foreach($connection in $connections) {{ $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+$connection.OwningProcess); $owner=Invoke-CimMethod -InputObject $process -MethodName GetOwnerSid; if($owner.ReturnValue -eq 0 -and $owner.Sid -eq $current) {{ Write-Output 'True'; break }} }}"
