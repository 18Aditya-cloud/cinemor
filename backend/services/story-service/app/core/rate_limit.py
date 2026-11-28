"""
Lightweight rate limiting, per signed-in person (or, before signing in, per visitor IP).

A sliding-window counter kept in process memory. This is enough to blunt brute-force and abuse on a single-instance
deployment. For multiple instances/workers, back this with Redis instead (the interface stays the same).

Who is counted:
- a request with a valid access token is counted for that person (user id), so people who share an IP
  (one office or college Wi-Fi, a NAT, localhost) never use up each other's limit. When an employee works on an
  organization project, the request is forwarded internally as the workspace owner; the token then carries the
  employee as "act", and the employee is counted, not the owner (so a whole team never shares one limit);
- other requests (log in, sign up, password reset...) are counted per visitor IP (see client_ip), and some also per
  email address (see hit / check / record), the way large SaaS sign-in services do it.

Every limit can be named with a `scope`, so several routes can share one budget (both sign-up routes, all the AI
generation routes) and one route can have two windows (per minute and per day).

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
_calls = 0

TESTING_FACTOR = 10
PRUNE_EVERY = 2000  # requests between sweeps of empty / old buckets (keeps memory bounded)
LONGEST_WINDOW = 24 * 3600
# headers a platform sets to the visitor's real IP (cannot be set by the visitor through that platform)
_PLATFORM_IP_HEADERS = ("cf-connecting-ip", "true-client-ip")


def _forwarded_ip(request: Request, hops: int) -> str | None:
    forwarded = request.headers.get("x-forwarded-for", "")
    parts = [part.strip() for part in forwarded.split(",") if part.strip()]
    if hops > 0 and len(parts) >= hops:
        return parts[-hops]
    return None


def client_ip(request: Request) -> str:
    """
    The caller's IP for rate limiting.

    1. CLIENT_IP_HEADER, when set (a header the platform writes, e.g. x-real-ip behind a Vercel rewrite,
       cf-connecting-ip behind Cloudflare).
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


# kept for older imports
_client_ip = client_ip


def _user_of(request: Request) -> str | None:
    """The signed-in person's id, from a valid access token (None without one). "act" wins over "sub"."""
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    try:
        from app.core.security import decode_access_token

        payload = decode_access_token(header[7:].strip())
        return str(payload.get("act") or payload.get("sub") or "") or None
    except Exception:  # noqa: BLE001 - an invalid token is counted by IP; the route itself refuses it
        return None


def who_is(request: Request) -> str:
    user = _user_of(request)
    return f"user:{user}" if user else f"ip:{client_ip(request)}"


def _allowed(limit: int) -> int:
    return limit * TESTING_FACTOR if settings.TESTING_MODE else limit


def _prune_locked(now: float) -> None:
    cutoff = now - LONGEST_WINDOW
    for key in [k for k, bucket in _hits.items() if not bucket or bucket[-1] <= cutoff]:
        del _hits[key]


def _too_many(retry: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many requests. Please slow down and try again shortly.",
        headers={"Retry-After": str(max(retry, 1))},
    )


def _take(key: tuple[str, str], limit: int, window_seconds: int, *, count: bool) -> None:
    """Refuse (429) when `key` already used `limit` in the window; otherwise count this one (if count)."""
    global _calls
    allowed = _allowed(limit)
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        _calls += 1
        if _calls % PRUNE_EVERY == 0:
            _prune_locked(now)
        bucket = [t for t in _hits.get(key, ()) if t > cutoff]
        if len(bucket) >= allowed:
            _hits[key] = bucket
            raise _too_many(int(window_seconds - (now - bucket[0])) + 1)
        if count:
            bucket.append(now)
        if bucket:
            _hits[key] = bucket
        else:
            _hits.pop(key, None)


def hit(scope: str, ident: str, *, limit: int, window_seconds: int) -> None:
    """Count one use of `scope` by `ident` (an IP, an email, "ip|email"...); 429 when over the limit."""
    _take((scope, ident), limit, window_seconds, count=True)


def check(scope: str, ident: str, *, limit: int, window_seconds: int) -> None:
    """429 when `ident` already reached the limit of `scope`; counts nothing (pair it with record)."""
    _take((scope, ident), limit, window_seconds, count=False)


def record(scope: str, ident: str) -> None:
    """Count one event for `scope` / `ident` without checking (e.g. a failed login, checked by `check`)."""
    with _lock:
        _hits.setdefault((scope, ident), []).append(time.monotonic())


def rate_limit(*, limit: int, window_seconds: int, scope: str | None = None):
    """
    A FastAPI dependency allowing `limit` requests per window per person (or per IP before sign-in).

    Without `scope` every route path counts on its own; routes given the same `scope` share one budget.
    """

    def dependency(request: Request) -> None:
        _take((scope or request.url.path, who_is(request)), limit, window_seconds, count=True)

    return dependency


def reset_all() -> None:
    """Forget every counter (tests only)."""
    with _lock:
        _hits.clear()
