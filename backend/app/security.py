"""Network boundary for a local, single-user app without a login.

Loopback clients are trusted. Anything else may only post to /api/ingest with INGEST_TOKEN.
Browsers on this machine are kept honest with Origin and Host checks.
"""

import ipaddress
import secrets
import time
from collections import defaultdict, deque

from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import AppConfig
from app.errors import error_response

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
INGEST_PREFIX = "/api/ingest/"
XML_UPLOAD_PATH = "/api/ingest/xml"
MULTIPART_OVERHEAD = 1024  # boundaries and part headers around the uploaded file


def is_loopback(host: str | None) -> bool:
    if host is None:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    return bool((mapped or address).is_loopback)


class RateLimiter:
    """Sliding one-minute window, in process. Enough for one user on one worker."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        hits = self._hits[key]
        while hits and hits[0] <= current - 60:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(current)
        return True


def limit_for(method: str, path: str) -> tuple[str, int]:
    if path.startswith(INGEST_PREFIX):
        return "ingest", 60
    if path == "/api/briefing/refresh":
        return "llm", 6
    return ("read", 1200) if method in SAFE_METHODS else ("write", 300)


class LocalOnlyMiddleware:
    def __init__(self, app: ASGIApp, config: AppConfig) -> None:
        self.app = app
        self.config = config
        self.limiter = RateLimiter()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rejection = self._check(Request(scope))
        if rejection is not None:
            status, code, message = rejection
            await error_response(status, code, message)(scope, receive, send)
            return
        await self.app(scope, receive, send)

    def _check(self, request: Request) -> tuple[int, str, str] | None:
        path, method = request.url.path, request.method
        client = request.client.host if request.client else None

        # Refused without counting: a website shares this computer's address with the real frontend,
        # so counting its requests would let it use up the user's own allowance.
        if self._from_another_site(request):
            return 403, "bad_origin", "Requests from this origin are not allowed."

        # Counted before the token check, so guessing tokens is limited too.
        bucket, limit = limit_for(method, path)
        if not self.limiter.allow(f"{client}:{bucket}", limit):
            return 429, "rate_limited", "Too many requests. Try again in a minute."

        if not is_loopback(client):
            if not path.startswith(INGEST_PREFIX) or method != "POST":
                return 403, "local_only", "This API only answers to the machine it runs on."
            if not self._has_token(request):
                return 401, "bad_token", "Phone sync needs a valid INGEST_TOKEN bearer token."

        return None

    def _from_another_site(self, request: Request) -> bool:
        """Browsers send Origin with scripted requests, but only Sec-Fetch-Site with images."""
        origin = request.headers.get("origin")
        if origin is not None:
            return origin not in self.config.origins
        return request.headers.get("sec-fetch-site") == "cross-site"

    def _has_token(self, request: Request) -> bool:
        expected = self.config.ingest_token
        if expected is None:
            return False
        scheme, _, given = request.headers.get("authorization", "").partition(" ")
        return scheme.lower() == "bearer" and secrets.compare_digest(
            given.strip().encode(), expected.get_secret_value().encode()
        )


class BodyTooLargeError(Exception):
    pass


class BodyLimitMiddleware:
    """Caps the request body by counting it as it arrives, since Content-Length can be left out."""

    def __init__(self, app: ASGIApp, config: AppConfig) -> None:
        self.app = app
        self.config = config

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = self._limit(scope["path"])
        declared = Headers(scope=scope).get("content-length", "")
        if declared.isdecimal() and int(declared) > limit:
            await self._refuse(scope, receive, send)
            return

        received, exceeded, started = 0, False, False

        async def counted_receive() -> Message:
            nonlocal received, exceeded
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                exceeded = True
                raise BodyTooLargeError
            return message

        async def guarded_send(message: Message) -> None:
            # FastAPI turns the error above into its own 400. Ours replaces it.
            nonlocal started
            if exceeded and not started:
                return
            started = True
            await send(message)

        try:
            await self.app(scope, counted_receive, guarded_send)
        except BodyTooLargeError:
            if started:
                raise
        if exceeded and not started:
            await self._refuse(scope, receive, send)

    def _limit(self, path: str) -> int:
        if path == XML_UPLOAD_PATH:
            return self.config.max_xml_upload_bytes + MULTIPART_OVERHEAD
        return self.config.max_json_body_bytes

    async def _refuse(self, scope: Scope, receive: Receive, send: Send) -> None:
        response = error_response(413, "too_large", "The request is larger than the limit.")
        response.headers["connection"] = "close"
        await response(scope, receive, send)
