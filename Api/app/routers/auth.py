import logging
import secrets
import time
from urllib.parse import urlencode, urlparse

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from jose import JWTError, jwt

from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _kc_backend_base() -> str:
    return f"{settings.KC_URL}/realms/{settings.KC_REALM}/protocol/openid-connect"


def _request_origin(request: Request) -> str:
    return str(request.base_url).rstrip("/")


def _request_callback_uri(request: Request) -> str:
    return str(request.url_for("auth_callback"))


def _kc_browser_base(request: Request) -> str:
    if settings.KC_PUBLIC_URL:
        public_origin = settings.KC_PUBLIC_URL.rstrip("/")
    else:
        internal = urlparse(settings.KC_URL)
        request_origin = urlparse(_request_origin(request))
        hostname = request_origin.hostname or internal.hostname or "localhost"
        scheme = request_origin.scheme or internal.scheme or "http"
        port = internal.port
        default_port = 443 if scheme == "https" else 80
        netloc = f"{hostname}:{port}" if port and port != default_port else hostname
        public_origin = f"{scheme}://{netloc}"
    return f"{public_origin}/realms/{settings.KC_REALM}/protocol/openid-connect"


async def _fetch_jwks() -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{_kc_backend_base()}/certs", timeout=10.0)
        resp.raise_for_status()
    return resp.json()


async def _validate_id_token(
    id_token: str,
    expected_nonce: str,
    access_token: str | None = None,
) -> dict:
    """Validate Keycloak id_token: signature (JWKS), nonce, aud, exp."""
    jwks = await _fetch_jwks()
    try:
        claims = jwt.decode(
            id_token,
            jwks,
            algorithms=["RS256"],
            audience=settings.KC_CLIENT_ID,
            access_token=access_token,
            options={"verify_exp": True},
        )
    except JWTError as exc:
        raise ValueError(f"JWT validation failed: {exc}") from exc

    if claims.get("nonce") != expected_nonce:
        raise ValueError("Nonce mismatch")

    return claims


async def refresh_tokens(request: Request) -> bool:
    """
    Attempt to refresh access token using refresh_token stored in session.
    Updates session in-place. Returns True on success, False on failure.
    """
    refresh_token = request.session.get("kc_refresh_token")
    if not refresh_token:
        return False

    token_url = f"{_kc_backend_base()}/token"
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                token_url,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": settings.KC_CLIENT_ID,
                    "client_secret": settings.KC_CLIENT_SECRET,
                },
                timeout=10.0,
            )
    except Exception as exc:
        logger.warning("Token refresh request failed: %s", exc)
        return False

    if resp.status_code != 200:
        logger.info("Token refresh returned %s — clearing session", resp.status_code)
        request.session.clear()
        return False

    data = resp.json()
    request.session["kc_refresh_token"] = data.get("refresh_token", refresh_token)
    request.session["kc_expires_at"] = int(time.time()) + data.get("expires_in", 300)
    return True


@router.get("/login", name="auth_login", include_in_schema=False)
async def login(request: Request):
    """Start OIDC Authorization Code Flow — redirect user to Keycloak."""
    state = secrets.token_urlsafe(16)
    nonce = secrets.token_urlsafe(16)
    redirect_uri = _request_callback_uri(request)
    request.session["oidc_state"] = state
    request.session["oidc_nonce"] = nonce
    request.session["oidc_redirect_uri"] = redirect_uri

    next_url = request.query_params.get("next", "/")
    request.session["next_url"] = next_url

    params = urlencode({
        "client_id": settings.KC_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid profile email",
        "state": state,
        "nonce": nonce,
    })
    return RedirectResponse(url=f"{_kc_browser_base(request)}/auth?{params}")


@router.get("/callback", name="auth_callback", include_in_schema=False)
async def callback(request: Request):
    """Handle Keycloak redirect: exchange code → tokens, store session."""
    code = request.query_params.get("code")
    state = request.query_params.get("state")

    if not code or not state:
        logger.warning("Callback called without code/state")
        return RedirectResponse(url="/auth/login")

    if state != request.session.get("oidc_state"):
        logger.warning("CSRF check failed: state mismatch")
        return RedirectResponse(url="/auth/login")

    # Exchange authorization code for tokens
    token_url = f"{_kc_backend_base()}/token"
    redirect_uri = request.session.get("oidc_redirect_uri") or _request_callback_uri(request)
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                token_url,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "client_id": settings.KC_CLIENT_ID,
                    "client_secret": settings.KC_CLIENT_SECRET,
                },
                timeout=15.0,
            )
    except Exception as exc:
        logger.error("Token exchange request failed: %s", exc)
        return RedirectResponse(url="/auth/login")

    if resp.status_code != 200:
        logger.error("Token exchange failed: %s %s", resp.status_code, resp.text)
        return RedirectResponse(url="/auth/login")

    token_data = resp.json()
    id_token = token_data.get("id_token")
    if not id_token:
        logger.error("No id_token in token response")
        return RedirectResponse(url="/auth/login")

    # Validate id_token (signature + nonce + aud + exp)
    expected_nonce = request.session.get("oidc_nonce", "")
    try:
        claims = await _validate_id_token(
            id_token=id_token,
            expected_nonce=expected_nonce,
            access_token=token_data.get("access_token"),
        )
    except ValueError as exc:
        logger.error("id_token validation failed: %s", exc)
        return RedirectResponse(url="/auth/login")

    # Keep the session cookie below browser limits by storing only the minimum state.
    request.session["kc_refresh_token"] = token_data.get("refresh_token", "")
    request.session["kc_id_token"] = id_token
    request.session["kc_expires_at"] = int(time.time()) + token_data.get("expires_in", 300)
    request.session["kc_user"] = {
        "sub": claims.get("sub"),
        "name": claims.get("name") or claims.get("preferred_username", ""),
        "email": claims.get("email", ""),
        "preferred_username": claims.get("preferred_username", ""),
    }

    # Clean up OIDC handshake state
    request.session.pop("oidc_state", None)
    request.session.pop("oidc_nonce", None)
    request.session.pop("oidc_redirect_uri", None)

    next_url = request.session.pop("next_url", "/")
    return RedirectResponse(url=next_url)


@router.get("/logout", name="auth_logout", include_in_schema=False)
async def logout(request: Request):
    """Clear session and redirect to Keycloak global logout."""
    id_token_hint = request.session.get("kc_id_token", "")
    post_logout_redirect_uri = _request_origin(request)
    request.session.clear()

    params: dict = {
        "client_id": settings.KC_CLIENT_ID,
        "post_logout_redirect_uri": post_logout_redirect_uri,
    }
    if id_token_hint:
        params["id_token_hint"] = id_token_hint

    return RedirectResponse(url=f"{_kc_browser_base(request)}/logout?{urlencode(params)}")
