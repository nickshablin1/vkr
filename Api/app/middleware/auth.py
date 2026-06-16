import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.status import HTTP_302_FOUND, HTTP_401_UNAUTHORIZED, HTTP_403_FORBIDDEN

from routers.auth import refresh_tokens

logger = logging.getLogger(__name__)

# Paths that bypass Keycloak auth entirely (OIDC handshake + static assets)
_SKIP_PREFIXES = ("/auth/", "/static/", "/static")
_SKIP_EXACT = {"/favicon.ico", "/login"}

# API routes: keep existing cookie-based auth so devices are unaffected
_API_PREFIX = "/v1/"
_API_PUBLIC_EXACT = {
    # Mobile app bootstrap and session lifecycle.
    "/v1/users/login",
    "/v1/users",
    "/v1/users/shifts",
    "/v1/users/sessions",
    "/v1/lines/all",
    "/v1/lines/all_mobile",
    "/v1/lines/sections",
    "/v1/products/sku",
    # Mobile production flow.
    "/v1/tasks",
    "/v1/tasks/create",
    "/v1/tasks/filtered",
    "/v1/tasks/close",
    "/v1/products/release",
}
_API_PUBLIC_PREFIXES = (
    "/v1/lines/sections/",
    "/v1/products/sku/",
)

# Docs: require Keycloak session (no role check — per ТЗ)
_ADMIN_PATHS = {"/docs", "/redoc", "/openapi.json"}


def _is_skip(path: str) -> bool:
    if path in _SKIP_EXACT:
        return True
    return any(path == p.rstrip("/") or path.startswith(p) for p in _SKIP_PREFIXES)


def _is_public_api(path: str) -> bool:
    normalized = path.rstrip("/") or path
    return normalized in _API_PUBLIC_EXACT or any(
        path.startswith(prefix) for prefix in _API_PUBLIC_PREFIXES
    )


def register_auth_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def auth_gate(request: Request, call_next):
        path = request.url.path

        # ── Static / OIDC endpoints ──────────────────────────────────────────
        if _is_skip(path):
            return await call_next(request)

        # ── API routes: legacy cookie auth (voice devices) OR Keycloak session ─
        if path.startswith(_API_PREFIX):
            if _is_public_api(path):
                return await call_next(request)
            # Legacy device cookie — hardware devices
            if request.cookies.get("auth_user"):
                return await call_next(request)
            # Keycloak session — web UI users
            kc_user = request.session.get("kc_user")
            kc_expires_at = request.session.get("kc_expires_at", 0)
            if kc_user:
                if time.time() < kc_expires_at - 30:
                    request.state.current_user = kc_user
                    return await call_next(request)
                refreshed = await refresh_tokens(request)
                if refreshed:
                    request.state.current_user = request.session.get("kc_user")
                    return await call_next(request)
            return JSONResponse(
                {"detail": "Unauthorized"}, status_code=HTTP_401_UNAUTHORIZED
            )

        # ── Everything else: require Keycloak session ────────────────────────
        kc_user = request.session.get("kc_user")
        expires_at = request.session.get("kc_expires_at", 0)

        if kc_user:
            if time.time() < expires_at - 30:
                # Valid token — attach user to request state and continue
                request.state.current_user = kc_user
                return await call_next(request)

            # Token expired — try silent refresh
            logger.debug("Access token expired, attempting refresh")
            refreshed = await refresh_tokens(request)
            if refreshed:
                request.state.current_user = request.session.get("kc_user")
                return await call_next(request)

            # Refresh failed — fall through to redirect

        # ── Not authenticated ────────────────────────────────────────────────
        if path in _ADMIN_PATHS or path.startswith("/docs/"):
            # Prefer JSON error for direct curl/browser access to docs
            return JSONResponse(
                {"detail": "Forbidden"}, status_code=HTTP_403_FORBIDDEN
            )

        # Save the originally requested URL so callback can redirect back
        next_url = request.url.path
        if request.url.query:
            next_url += "?" + request.url.query
        from urllib.parse import urlencode
        return RedirectResponse(
            url=f"/auth/login?{urlencode({'next': next_url})}",
            status_code=HTTP_302_FOUND,
        )
