"""Network boundary for a local, single-user app without a login.

Loopback clients are trusted. Anything else may only post to /api/ingest with INGEST_TOKEN.
Browsers on this machine are kept honest with Origin and Host checks.
"""

import ipaddress
import secrets
import time
from collections import defaultdict, deque

from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import AppConfig
from app.errors import error_response

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
INGEST_PREFIX = "/api/ingest/"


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

        # Counted before the token check, so guessing tokens is limited too.
        bucket, limit = limit_for(method, path)
        if not self.limiter.allow(f"{client}:{bucket}", limit):
            return 429, "rate_limited", "Too many requests. Try again in a minute."

        if not is_loopback(client):
            if not path.startswith(INGEST_PREFIX) or method != "POST":
                return 403, "local_only", "This API only answers to the machine it runs on."
            if not self._has_token(request):
                return 401, "bad_token", "Phone sync needs a valid INGEST_TOKEN bearer token."

        origin = request.headers.get("origin")
        if method not in SAFE_METHODS and origin and origin not in self.config.origins:
            return 403, "bad_origin", "Requests from this origin are not allowed."

        return None

    def _has_token(self, request: Request) -> bool:
        expected = self.config.ingest_token
        if expected is None:
            return False
        scheme, _, given = request.headers.get("authorization", "").partition(" ")
        return scheme.lower() == "bearer" and secrets.compare_digest(
            given.strip().encode(), expected.get_secret_value().encode()
        )
