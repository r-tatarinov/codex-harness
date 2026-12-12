import hmac
import secrets
import threading
import time
from pathlib import Path
from typing import Literal

from litestar import Response
from litestar.exceptions import NotAuthorizedException

from ..checks.storage import AtomicFile


class BrowserSession:
    def __init__(
        self, directory: Path, port: int, mode: Literal["init", "ui", "global"]
    ) -> None:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory = directory
        key = AtomicFile(directory / "browser-key")
        if not key.path.exists():
            key.write_text(secrets.token_hex(32), exclusive=True)
        self._secret = bytes.fromhex(key.read_text())
        if len(self._secret) != 32:
            raise ValueError("Invalid local browser key")
        self.mode = mode
        self.host = f"127.0.0.1:{port}" if port != 80 else "127.0.0.1"
        self.cookie = f"harness_{port}"
        self.token = secrets.token_urlsafe(32)
        self._lock = threading.Lock()

    def login(self, token: str, response: Response) -> None:
        with self._lock:
            if not self.token or not secrets.compare_digest(self.token, token):
                raise NotAuthorizedException(
                    detail="Reopen the link printed by Harness"
                )
            self.token = ""
        expires = str(int(time.time()) + 8 * 60 * 60)
        response.set_cookie(
            self.cookie,
            f"{expires}.{self._signature(expires)}",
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
