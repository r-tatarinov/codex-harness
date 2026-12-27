import json
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from desktop_environment import DesktopEnvironment
from smoke_directory import SmokeDirectory


class DesktopSmoke:
    DESKTOP_ENVIRONMENT = DesktopEnvironment

    def __init__(self, root: Path) -> None:
        self.environment = self.DESKTOP_ENVIRONMENT(root, Path(sys.executable), 40)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            self.port = listener.getsockname()[1]
        self.flags = ("--port", str(self.port))
        self.receipt = self.environment.ui / "desktop.json"
        self.state = self.environment.ui / f"server-{self.port}.json"
        self.registered: dict = {}

    def run(self) -> None:
        assert self.environment.cli("--version").startswith("codex-harness ")
        assert not list(self.environment.home.iterdir())
        try:
            self.verify_codex_preview()
            self.verify_launcher()
            self.verify_opening()
            self.verify_cold_origin()
            self.verify_removal()
        except BaseException:
            self.environment.logs()
            raise
        finally:
            self.environment.cleanup(self.port)
        print(
            sys.platform,
            "desktop launcher, repeated and concurrent opening, restart and removal passed",
        )

    def verify_codex_preview(self) -> None:
        location = {
            "darwin": "Applications/Codex.app/Contents/Resources/codex-cli/bin/codex",
            "linux": ".local/lib/chatgpt/resources/codex",
            "win32": "Local/Programs/Codex/resources/codex.exe",
        }[sys.platform]
        executable = self.environment.home / location
        executable.parent.mkdir(parents=True)
        executable.touch(mode=0o700)
        with patch.dict(self.environment.env, PATH=str(self.environment.home)):
            preview = self.environment.cli("desktop-setup", "--dry-run", *self.flags)
        assert json.loads(preview)["codex"].startswith("Codex Desktop (")

    def verify_launcher(self) -> None:
        self.environment.cli("ui", "--install-app", *self.flags)
        first = self.receipt.read_bytes()
        self.registered = json.loads(first)["files"]
        assert all(Path(path).is_file() for path in self.registered)
        self.environment.cli("ui", "--install-app", *self.flags)
        assert self.receipt.read_bytes() == first

    def verify_opening(self) -> None:
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert all(
                "Open this private link" in out
                for out in pool.map(self.launch, range(2))
            )
        identity = json.loads(self.state.read_text())["identity"]
        self.launch(0)
        assert json.loads(self.state.read_text())["identity"] == identity
        self.environment.cli("ui", "--stop", *self.flags)
        assert not self.state.exists()
        self.environment.cli("ui", "--stop", *self.flags)
        time.sleep(1.2)
        assert not self.state.exists()
        self.previous_identity = identity

    def verify_cold_origin(self) -> None:
        http = build_opener(ProxyHandler({}))
        origin = f"http://127.0.0.1:{self.port}"
        with http.open(origin + "/", timeout=20) as response:
            assert response.status == 200
        request = Request(
            origin + "/session", headers={"X-Harness": "1", "Origin": origin}
        )
        with http.open(request, timeout=15) as response:
            assert response.status == 200
            assert "HttpOnly" in response.headers["Set-Cookie"]
        request = Request(
            origin + "/session",
            headers={"X-Harness": "1", "Origin": "https://example.com"},
        )
        try:
            http.open(request, timeout=10)
        except HTTPError as error:
            assert error.code == 403
        else:
            raise AssertionError("Cross-origin session accepted")
        self.environment.cli("ui", "--stop", *self.flags)
        self.launch(0)
        assert json.loads(self.state.read_text())["identity"] != self.previous_identity
        self.environment.cli("ui", "--stop", *self.flags)

    def launch(self, _: int) -> str:
        return self.environment.cli("ui", "--background", "--no-browser", *self.flags)

    def verify_removal(self) -> None:
        self.environment.cli("ui", "--uninstall-app", *self.flags)
        assert not self.receipt.exists()
        assert all(not Path(path).exists() for path in self.registered)
        self.environment.cli("ui", "--uninstall-app", *self.flags)


with SmokeDirectory() as temporary:
    DesktopSmoke(Path(temporary)).run()
