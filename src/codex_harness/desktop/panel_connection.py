import json
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from codex_harness.checks.atomic_file import AtomicFile
from codex_harness.panel_busy_error import PanelBusyError

from .panel_instance import PanelInstance


class PanelConnection:
    def __init__(self, port: int, record: AtomicFile) -> None:
        self.port = port
        self.record = record
        self._http = build_opener(ProxyHandler({}))

    def status(self) -> dict | None:
        try:
            return self.request("/application")
        except (URLError, FileNotFoundError):
            return None

    def request(self, route: str, payload: dict | None = None) -> dict:
        instance = self.read_instance()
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
            if (
                route == "/application"
                and exc.code == 401
                and self.read_instance().identity != instance.identity
            ):
                raise
            if exc.code == 409:
                raise PanelBusyError(
                    "Panel has active work; wait for it to finish"
                ) from exc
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

    def read_instance(self) -> PanelInstance:
        instance = PanelInstance(**self.record.read_json())
        if instance.port != self.port:
            raise ValueError("Panel state does not match the requested port")
        return instance

    def wake(self) -> None:
        origin = (
            f"http://127.0.0.1:{self.port}" if self.port != 80 else "http://127.0.0.1"
        )
        with self._http.open(origin + "/", timeout=15) as response:
            response.read(1)
