import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from .checks.config import HARNESS_ROOT
from .checks.locking import FileLock
from .checks.storage import AtomicFile
from .ui_schema import WINDOWS_BACKGROUND_FLAGS, PanelInstance


class PanelClient:
    def __init__(self, port: int, directory: Path | None = None) -> None:
        self.port = port
        self.directory = directory or HARNESS_ROOT / "ui"
        self.record = AtomicFile(self.directory / f"server-{port}.json")
        self._http = build_opener(ProxyHandler({}))

    def start(self, cwd: Path | None, *, no_browser: bool) -> str:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with FileLock(self.directory / f"start-{self.port}.lock").held():
            if self.status() is None:
                self._spawn(cwd)
            result = self.request(
                "/application/open",
                {"cwd": str(cwd.resolve()) if cwd else None},
            )
        url = result["url"]
        if not isinstance(url, str):
            raise TypeError("Invalid panel launch response")
        if no_browser:
            print(f"Open this private link in a local browser: {url}")
        return url

    def stop(self) -> None:
        original = self.status()
        if original is None:
            return
        self.request("/application/stop", {"confirmed": True})
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if not self.record.path.exists():
                return
            current = self.status()
            if current is not None and current["identity"] != original["identity"]:
                return
            time.sleep(0.1)
        raise RuntimeError("Panel is still stopping; let its active requests finish")

    def status(self) -> dict | None:
        if not self.record.path.exists():
            return None
        try:
            return self.request("/application")
        except (URLError, FileNotFoundError):
            return None

    def request(self, route: str, payload: dict | None = None) -> dict:
        instance = PanelInstance(**self.record.read_json())
        if instance.port != self.port:
            raise ValueError("Panel state does not match the requested port")
        request = Request(
            instance.origin + route,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={
                "Origin": instance.origin,
                "Content-Type": "application/json",
                "X-Harness": "1",
                "X-Harness-Control": instance.token,
                "X-Harness-Instance": instance.identity,
            },
        )
        try:
            with self._http.open(request, timeout=5) as response:
                result = json.load(response)
        except HTTPError as exc:
            raise RuntimeError(
                f"Panel request failed (HTTP {exc.code}); another operation may be in progress or the port belongs to another installation"
            ) from exc
        if not isinstance(result, dict):
            raise TypeError("Invalid panel response")
        if route == "/application" and (
            result.get("identity") != instance.identity
            or result.get("port") != self.port
        ):
            raise RuntimeError("The port does not belong to this Harness instance")
        return result

    def _spawn(self, cwd: Path | None) -> None:
        executable = Path(sys.executable)
        if os.name == "nt" and executable.name.lower() == "pythonw.exe":
            executable = executable.with_name("python.exe")
        command = [
            str(executable),
            "-c",
            "from codex_harness.cli import main; raise SystemExit(main())",
            "ui",
            "--background-child",
            "--no-browser",
            "--port",
            str(self.port),
        ]
        if cwd is not None:
            command.extend(("--cwd", str(cwd.resolve())))
        log = self.directory / f"server-{self.port}.log"
        if log.is_symlink():
            raise ValueError("Symlinked panel log is unsupported")
        descriptor = os.open(log, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
        with os.fdopen(descriptor, "ab") as output:
            process = subprocess.Popen(
                command,
                cwd=Path.home(),
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=output,
                start_new_session=os.name != "nt",
                creationflags=(WINDOWS_BACKGROUND_FLAGS if os.name == "nt" else 0),
            )
        self._wait_ready(process, log)

    def _wait_ready(self, process: subprocess.Popen, log: Path) -> None:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Panel failed to start. Inspect {log}")
            if self.status() is not None:
                return
            time.sleep(0.1)
        raise RuntimeError(f"Panel startup timed out. Inspect {log}")
