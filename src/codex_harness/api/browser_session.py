import hmac
import secrets
import threading
import time
from pathlib import Path
from typing import Literal

from litestar import Response
from litestar.exceptions import NotAuthorizedException

from codex_harness.checks.atomic_file import AtomicFile


class BrowserSession:
    ATOMIC_FILE = AtomicFile

    def __init__(
        self, directory: Path, port: int, mode: Literal["init", "ui", "global"]
    ) -> None:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory = directory
        key = self.ATOMIC_FILE(directory / "browser-key")
        if not key.path.exists():
            key.write_text(secrets.token_hex(32), exclusive=True)
        self._secret = bytes.fromhex(key.read_text())
        if len(self._secret) != 32:
            raise ValueError("Invalid local browser key")
        self.mode = mode
        self.port = port
        self.host = f"127.0.0.1:{port}" if port != 80 else "127.0.0.1"
        self.cookie = f"harness_{port}"
        self.token = secrets.token_urlsafe(32)
        self._tokens = {self.token: None}
        self._lock = threading.Lock()

    def login(self, token: str, response: Response) -> None:
        with self._lock:
            if token not in self._tokens:
                raise NotAuthorizedException(
                    detail="Reopen the link printed by Harness"
                )
            del self._tokens[token]
            if token == self.token:
                self.token = ""
        self.renew(response)

    def launch_url(self) -> str:
        with self._lock:
            self.token = secrets.token_urlsafe(32)
            self._tokens[self.token] = None
            while len(self._tokens) > 8:
                del self._tokens[next(iter(self._tokens))]
            return f"http://{self.host}/index.html#/?token={self.token}"

    def renew(self, response: Response) -> None:
        lifetime = 30 * 24 * 60 * 60
        expires = str(int(time.time()) + lifetime)
        response.set_cookie(
            self.cookie,
            f"{expires}.{self._signature(expires)}",
            max_age=lifetime,
            path="/",
            httponly=True,
            samesite="strict",
        )

    def authenticated(self, value: str) -> bool:
        expires, _, signature = value.partition(".")
        return (
            value.isascii()
            and len(expires) <= 12
            and expires.isdecimal()
            and int(expires) > time.time()
            and secrets.compare_digest(signature, self._signature(expires))
        )

    def _signature(self, expires: str) -> str:
        value = f"{self.host}/{expires}".encode()
        return hmac.digest(self._secret, value, "sha256").hex()
