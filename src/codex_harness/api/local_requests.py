import asyncio

from litestar.connection import ASGIConnection
from litestar.datastructures import MutableScopeHeaders
from litestar.exceptions import (
    HTTPException,
    NotAuthorizedException,
    PermissionDeniedException,
)
from litestar.handlers import BaseRouteHandler
from litestar.types import Message, Scope

from codex_harness.desktop.local_peer import LocalPeer

from .browser_session import BrowserSession


class LocalRequests:
    max_body_size = 1_048_576

    def __init__(self, host: str, peer: LocalPeer) -> None:
        self.host = host
        self.peer = peer
        self.origin = f"http://{host}"

    def check(self, connection: ASGIConnection, handler: BaseRouteHandler) -> None:
        headers = connection.headers
        if headers.getall("host", []) != [self.host]:
            raise PermissionDeniedException(detail="Invalid host")
        if headers.getall("origin", []) not in ([], [self.origin]):
            raise PermissionDeniedException(detail="Invalid origin")
        if headers.getall("sec-fetch-site", []) not in ([], ["none"], ["same-origin"]):
            raise PermissionDeniedException(detail="Cross-origin access denied")
        if connection.scope.get("method") == "POST":
            self._check_submission(connection)

    def _check_submission(self, connection: ASGIConnection) -> None:
        headers = connection.headers
        if headers.get("origin") != self.origin:
            raise PermissionDeniedException(detail="Missing local request proof")
        types = headers.getall("content-type", [])
        if len(types) != 1 or types[0].partition(";")[0] != "application/json":
            raise HTTPException(status_code=415, detail="Expected JSON")
        sizes = headers.getall("content-length", [])
        size = sizes[0] if len(sizes) == 1 else ""
        if not size.isdecimal() or len(size) > 7 or int(size) > self.max_body_size:
            raise HTTPException(status_code=413, detail="Invalid request size")

    async def authorize(
        self, connection: ASGIConnection, handler: BaseRouteHandler
    ) -> None:
        if connection.headers.getall("x-harness", []) != ["1"]:
            raise PermissionDeniedException(detail="Use the local Harness interface")
        if connection.url.path in {
            "/application",
            "/application/open",
            "/application/stop",
        } and connection.app.state.panel.authorized(connection.headers):
            return
        if (
            connection.scope.get("method") == "POST"
            and connection.url.path == "/session"
        ):
            return
        session: BrowserSession = connection.app.state.session
        if session.authenticated(connection.cookies.get(session.cookie, "")):
            if handler.opt.get("local_only") and not await self._same_user(connection):
                raise PermissionDeniedException(detail="Local browser required")
            return
        if (
            connection.scope.get("method") == "GET"
            and connection.url.path == "/session"
            and await self._same_user(connection)
        ):
            return
        raise NotAuthorizedException(
            detail="Reconnect using the link printed by Harness"
        )

    async def _same_user(self, connection: ASGIConnection) -> bool:
        client = connection.client
        return (
            client is not None
            and client.host == "127.0.0.1"
            and await asyncio.to_thread(self.peer.same_user, client.port)
        )

    def secure_headers(self, message: Message, scope: Scope) -> None:
        if message["type"] == "http.response.start":
            MutableScopeHeaders.from_message(message).update(
                {
                    "Cache-Control": "no-store",
                    "Referrer-Policy": "no-referrer",
                    "X-Content-Type-Options": "nosniff",
                    "X-Frame-Options": "DENY",
                    "Cross-Origin-Resource-Policy": "same-origin",
                    "Content-Security-Policy": (
                        "default-src 'self'; base-uri 'none'; object-src 'none'; "
                        "form-action 'self'; frame-ancestors 'none'; "
                        "style-src 'self' 'unsafe-inline'; img-src 'self' data:"
                    ),
                }
            )
