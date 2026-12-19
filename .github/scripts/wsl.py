import json
import os
import subprocess
import sys
from pathlib import Path

from codex_harness import __version__
from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.desktop.activation_state import ActivationState
from codex_harness.desktop.panel_client import PanelClient
from codex_harness.desktop.wsl_launcher import WslLauncher


def main() -> None:
    if "--logs" in sys.argv:
        for log in (HARNESS_ROOT / "ui").glob("*.log"):
            print(log.name, log.read_text(errors="replace")[-16000:])
        client = PanelClient(17865)
        print("WSL listener:", client.process.listener_running())
        print("WSL backend:", client.connection.status() is not None)
        return
    client = PanelClient(17865)
    if "--cleanup" in sys.argv:
        client.startup.set_enabled(False)
        client.process.activation.path.unlink(missing_ok=True)
        client.stop()
        return
    state = ActivationState(**client.process.activation.read_json())
    environment = Path(f"/proc/{state.pid}/environ").read_bytes().split(b"\0")
    assert b"HARNESS_WSL_LOGIN=ready" in environment
    if "--verify" in sys.argv:
        return
    assert client.startup.launcher.status()["installed"]
    assert isinstance(client.startup.launcher, WslLauncher)
    assert client.process.listener_running()
    client.stop()
    assert "--distribution" in client.startup.launcher.activation.command
    assert "--activation-listener" in client.startup.launcher._command()
    host = client.startup.launcher.host
    print(
        json.dumps(
            {
                "distribution": os.environ["WSL_DISTRO_NAME"],
                "shortcut": host.windows_path(client.startup.launcher.target),
                "output": client.startup.launcher.output,
                "errors": client.startup.launcher.errors,
                "url": client.start(None),
                "version": __version__,
                "arguments": subprocess.list2cmdline(
                    client.startup.launcher.shortcut.command[1:]
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
