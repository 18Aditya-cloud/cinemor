"""
Lightweight rate limiting, per signed-in person (or, before signing in, per visitor IP).

A fixed-window counter kept in process memory. This is enough to blunt brute-force and abuse on a single-instance
deployment. For multiple instances/workers, back this with Redis instead (the interface stays the same).

Who is counted:
- a request with a valid access token is counted for that person (user id), so people who share an IP
  (one office or college Wi-Fi, a NAT, localhost) never use up each other's limit;
- other requests (log in, sign up, password reset...) are counted per visitor IP (see _client_ip).

TESTING_MODE (settings) makes every limit 10x looser, for team testing.
"""

from __future__ import annotations

import os
import threading
import time

from fastapi import HTTPException, Request, status

from app.core.config import settings

_lock = threading.Lock()
_hits: dict[tuple[str, str], list[float]] = {}

TESTING_FACTOR = 10
# headers a platform sets to the visitor's real IP (cannot be set by the visitor through that platform)
_PLATFORM_IP_HEADERS = ("cf-connecting-ip", "true-client-ip")


def _forwarded_ip(request: Request, hops: int) -> str | None:
    forwarded = request.headers.get("x-forwarded-for", "")
    parts = [part.strip() for part in forwarded.split(",") if part.strip()]
    if hops > 0 and len(parts) >= hops:
        return parts[-hops]
    return None


def _client_ip(request: Request) -> str:
    """
    The caller's IP for rate limiting.

    1. CLIENT_IP_HEADER, when set (a header the platform writes, e.g. cf-connecting-ip).
    2. On Render (RENDER is set there): cf-connecting-ip / true-client-ip when present, otherwise the right-most
       X-Forwarded-For entry (the address Render's proxy saw).
    3. TRUSTED_PROXY_HOPS > 0: that entry counted from the RIGHT of X-Forwarded-For (each proxy appends the address
       it saw; anything further left was written by the client and can be faked).
    4. The socket peer.
    """
    if settings.CLIENT_IP_HEADER:
        value = request.headers.get(settings.CLIENT_IP_HEADER.lower(), "").split(",")[0].strip()
        if value:
            return value
    hops = settings.TRUSTED_PROXY_HOPS
    if os.getenv("RENDER"):
        for header in _PLATFORM_IP_HEADERS:
            value = request.headers.get(header, "").split(",")[0].strip()
            if value:
                return value
        hops = max(hops, 1)
    ip = _forwarded_ip(request, hops)
    if ip:
        return ip
    return request.client.host if request.client else "unknown"


def _user_of(request: Request) -> str | None:
    """The signed-in person's id, from a valid access token (None without one)."""
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    try:
        from app.core.security import decode_access_token

        return str(decode_access_token(header[7:].strip()).get("sub") or "") or None
    except Exception:  # noqa: BLE001 - an invalid token is counted by IP; the route itself refuses it
        return None


def who_is(request: Request) -> str:
    user = _user_of(request)
    return f"user:{user}" if user else f"ip:{_client_ip(request)}"


def rate_limit(*, limit: int, window_seconds: int):
    """Return a FastAPI dependency allowing `limit` requests per window per person (or per IP before sign-in)."""

    def dependency(request: Request) -> None:
        allowed = limit * TESTING_FACTOR if settings.TESTING_MODE else limit
        key = (request.url.path, who_is(request))
        now = time.monotonic()
        cutoff = now - window_seconds
        with _lock:
            bucket = [t for t in _hits.get(key, ()) if t > cutoff]
            if len(bucket) >= allowed:
                retry = int(window_seconds - (now - bucket[0])) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please slow down and try again shortly.",
                    headers={"Retry-After": str(max(retry, 1))},
                )
            bucket.append(now)
            _hits[key] = bucket

    return dependency