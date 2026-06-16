from __future__ import annotations

import argparse
import ipaddress
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx


ROOT_DIR = Path(__file__).resolve().parents[1]
APP_ENV_PATH = ROOT_DIR / "app" / ".env"
COMPOSE_FILE = ROOT_DIR / "docker-compose.keycloak.yml"
# Keycloak usernames allow only a restricted ASCII character set, so we keep
# login names ASCII and store the requested Russian names in the profile.
EXTRA_DEFAULT_USERS = (
    {
        "username": "admin",
        "password": "111",
        "email": "admin@example.local",
        "first_name": "Admin",
        "last_name": "",
    },
    {
        "username": "yakov.linevich",
        "password": "111",
        "email": "yakov.linevich@example.local",
        "first_name": "Яков",
        "last_name": "Линевич",
    },
    {
        "username": "ilya.lemiakin",
        "password": "111",
        "email": "ilya.lemiakin@example.local",
        "first_name": "Илья",
        "last_name": "Лемякин",
    },
    {
        "username": "nikita.shablin",
        "password": "111",
        "email": "nikita.shablin@example.local",
        "first_name": "Никита",
        "last_name": "Шаблин",
    },
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Start and configure a local Keycloak for Voice API."
    )
    parser.add_argument("--keycloak-url", default="http://localhost:8080")
    parser.add_argument("--admin-user", default="admin")
    parser.add_argument("--admin-password", default="admin")
    parser.add_argument("--realm", default="voice")
    parser.add_argument("--client-id", default="voice-api")
    parser.add_argument("--client-secret", default="voice-api-local-dev-secret")
    parser.add_argument("--redirect-uri", default="http://localhost:8000/auth/callback")
    parser.add_argument("--post-logout-uri", default="http://localhost:8000")
    parser.add_argument("--test-username", default="voice.test")
    parser.add_argument("--test-password", default="VoiceTest123")
    parser.add_argument("--test-email", default="voice.test@example.local")
    parser.add_argument("--test-first-name", default="Voice")
    parser.add_argument("--test-last-name", default="Tester")
    parser.add_argument("--session-secret")
    parser.add_argument("--env-file", type=Path, default=APP_ENV_PATH)
    parser.add_argument("--skip-docker", action="store_true")
    parser.add_argument("--startup-timeout", type=int, default=90)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    existing_env = read_env_file(args.env_file)
    session_secret = (
        args.session_secret
        or existing_env.get("SESSION_SECRET_KEY")
        or secrets.token_hex(32)
    )
    keycloak_url = args.keycloak_url.rstrip("/")

    if not wait_for_keycloak(keycloak_url, timeout=5):
        if args.skip_docker:
            raise RuntimeError(
                "Keycloak is not reachable and --skip-docker was provided."
            )
        ensure_keycloak_container()
        if not wait_for_keycloak(keycloak_url, timeout=args.startup_timeout):
            raise RuntimeError("Keycloak did not become ready in time.")

    with httpx.Client(timeout=20.0) as client:
        token = get_admin_token(
            client=client,
            keycloak_url=keycloak_url,
            username=args.admin_user,
            password=args.admin_password,
        )
        ensure_realm(client=client, token=token, keycloak_url=keycloak_url, realm=args.realm)
        client_uuid, client_secret = ensure_client(
            client=client,
            token=token,
            keycloak_url=keycloak_url,
            realm=args.realm,
            client_id=args.client_id,
            desired_secret=args.client_secret,
            redirect_uri=args.redirect_uri,
            post_logout_uri=args.post_logout_uri,
        )
        user_ids: list[tuple[str, str]] = []
        for user in build_default_users(args):
            user_id = ensure_user(
                client=client,
                token=token,
                keycloak_url=keycloak_url,
                realm=args.realm,
                username=user["username"],
                password=user["password"],
                email=user["email"],
                first_name=user["first_name"],
                last_name=user["last_name"],
            )
            user_ids.append((user["username"], user_id))

    sync_env_file(
        args.env_file,
        {
            "KC_URL": keycloak_url,
            "KC_REALM": args.realm,
            "KC_CLIENT_ID": args.client_id,
            "KC_CLIENT_SECRET": client_secret,
            "KC_REDIRECT_URI": args.redirect_uri,
            "KC_POST_LOGOUT_URI": args.post_logout_uri,
            "SESSION_SECRET_KEY": session_secret,
        },
    )

    print(f"Keycloak URL: {keycloak_url}")
    print(f"Realm: {args.realm}")
    print(f"Client: {args.client_id} ({client_uuid})")
    print(f"Client secret synced to: {args.env_file}")
    print("Users:")
    for username, user_id in user_ids:
        print(f"  - {username} ({user_id})")
    return 0


def build_default_users(args: argparse.Namespace) -> list[dict[str, str]]:
    users = [
        {
            "username": args.test_username,
            "password": args.test_password,
            "email": args.test_email,
            "first_name": args.test_first_name,
            "last_name": args.test_last_name,
        }
    ]
    users.extend(EXTRA_DEFAULT_USERS)
    return users


def wait_for_keycloak(keycloak_url: str, timeout: int) -> bool:
    deadline = time.monotonic() + timeout
    readiness_url = f"{keycloak_url}/realms/master/.well-known/openid-configuration"
    while time.monotonic() < deadline:
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(readiness_url)
                if response.status_code == 200:
                    return True
        except httpx.HTTPError:
            pass
        time.sleep(2)
    return False


def ensure_keycloak_container() -> None:
    command = ["docker", "compose", "-f", str(COMPOSE_FILE), "up", "-d"]
    subprocess.run(command, cwd=ROOT_DIR, check=True)


def get_admin_token(
    client: httpx.Client,
    keycloak_url: str,
    username: str,
    password: str,
) -> str:
    response = client.post(
        f"{keycloak_url}/realms/master/protocol/openid-connect/token",
        data={
            "client_id": "admin-cli",
            "username": username,
            "password": password,
            "grant_type": "password",
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    response.raise_for_status()
    return response.json()["access_token"]


def admin_request(
    client: httpx.Client,
    method: str,
    url: str,
    token: str,
    expected: int | tuple[int, ...] = (200,),
    **kwargs: Any,
) -> httpx.Response:
    if isinstance(expected, int):
        expected = (expected,)
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token}"
    response = client.request(method, url, headers=headers, **kwargs)
    if response.status_code not in expected:
        raise RuntimeError(
            f"{method} {url} failed with {response.status_code}: {response.text}"
        )
    return response


def ensure_realm(
    client: httpx.Client,
    token: str,
    keycloak_url: str,
    realm: str,
) -> None:
    realm_url = f"{keycloak_url}/admin/realms/{realm}"
    response = client.get(realm_url, headers={"Authorization": f"Bearer {token}"})
    if response.status_code == 404:
        admin_request(
            client,
            "POST",
            f"{keycloak_url}/admin/realms",
            token,
            expected=201,
            json={
                "realm": realm,
                "enabled": True,
                "displayName": "Voice",
                "registrationAllowed": False,
                "resetPasswordAllowed": True,
                "rememberMe": True,
                "loginWithEmailAllowed": True,
                "duplicateEmailsAllowed": False,
            },
        )
        return
    response.raise_for_status()


def ensure_client(
    client: httpx.Client,
    token: str,
    keycloak_url: str,
    realm: str,
    client_id: str,
    desired_secret: str,
    redirect_uri: str,
    post_logout_uri: str,
) -> tuple[str, str]:
    clients_url = f"{keycloak_url}/admin/realms/{realm}/clients"
    response = admin_request(
        client,
        "GET",
        f"{clients_url}?clientId={client_id}",
        token,
        expected=200,
    )
    clients = response.json()
    origin = build_origin(post_logout_uri)
    redirect_uris = build_redirect_uris(redirect_uri, post_logout_uri)
    web_origins = build_web_origins(redirect_uri, post_logout_uri)
    payload = {
        "clientId": client_id,
        "name": "Voice API",
        "enabled": True,
        "protocol": "openid-connect",
        "clientAuthenticatorType": "client-secret",
        "publicClient": False,
        "secret": desired_secret,
        "standardFlowEnabled": True,
        "directAccessGrantsEnabled": False,
        "serviceAccountsEnabled": False,
        "implicitFlowEnabled": False,
        "frontchannelLogout": True,
        "rootUrl": origin,
        "baseUrl": origin,
        "redirectUris": redirect_uris,
        "webOrigins": web_origins,
        "attributes": {
            "post.logout.redirect.uris": "+",
        },
    }

    if clients:
        client_uuid = clients[0]["id"]
        payload["id"] = client_uuid
        admin_request(
            client,
            "PUT",
            f"{clients_url}/{client_uuid}",
            token,
            expected=204,
            json=payload,
        )
    else:
        admin_request(
            client,
            "POST",
            clients_url,
            token,
            expected=201,
            json=payload,
        )
        response = admin_request(
            client,
            "GET",
            f"{clients_url}?clientId={client_id}",
            token,
            expected=200,
        )
        clients = response.json()
        client_uuid = clients[0]["id"]

    secret_response = admin_request(
        client,
        "GET",
        f"{clients_url}/{client_uuid}/client-secret",
        token,
        expected=200,
    )
    client_secret = secret_response.json()["value"]
    return client_uuid, client_secret


def ensure_user(
    client: httpx.Client,
    token: str,
    keycloak_url: str,
    realm: str,
    username: str,
    password: str,
    email: str,
    first_name: str,
    last_name: str,
) -> str:
    users_url = f"{keycloak_url}/admin/realms/{realm}/users"
    response = admin_request(
        client,
        "GET",
        users_url,
        token,
        expected=200,
        params={"username": username, "exact": "true"},
    )
    users = response.json()
    payload = {
        "username": username,
        "enabled": True,
        "emailVerified": True,
        "email": email,
        "firstName": first_name,
        "lastName": last_name,
    }

    if users:
        user_id = users[0]["id"]
        admin_request(
            client,
            "PUT",
            f"{users_url}/{user_id}",
            token,
            expected=204,
            json=payload,
        )
    else:
        admin_request(
            client,
            "POST",
            users_url,
            token,
            expected=201,
            json=payload,
        )
        response = admin_request(
            client,
            "GET",
            users_url,
            token,
            expected=200,
            params={"username": username, "exact": "true"},
        )
        users = response.json()
        user_id = users[0]["id"]

    admin_request(
        client,
        "PUT",
        f"{users_url}/{user_id}/reset-password",
        token,
        expected=204,
        json={
            "type": "password",
            "value": password,
            "temporary": False,
        },
    )
    return user_id


def build_origin(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def build_redirect_uris(redirect_uri: str, post_logout_uri: str) -> list[str]:
    origins = build_allowed_origins(redirect_uri, post_logout_uri)
    uris: set[str] = set()
    for origin in origins:
        uris.add(origin)
        uris.add(f"{origin}/*")
    return sorted(uris)


def build_web_origins(redirect_uri: str, post_logout_uri: str) -> list[str]:
    return sorted(build_allowed_origins(redirect_uri, post_logout_uri))


def build_allowed_origins(redirect_uri: str, post_logout_uri: str) -> set[str]:
    origins = {
        build_origin(redirect_uri),
        build_origin(post_logout_uri),
    }
    for host in discover_client_hosts():
        origins.add(replace_host(build_origin(redirect_uri), host))
        origins.add(replace_host(build_origin(post_logout_uri), host))
    return origins


def discover_client_hosts() -> set[str]:
    hosts = {"localhost", "127.0.0.1"}
    preferred_ip = pick_preferred_ipv4(discover_ipv4_candidates())
    if preferred_ip:
        hosts.add(preferred_ip)

    for candidate in (socket.gethostname(), socket.getfqdn()):
        candidate = candidate.strip()
        if candidate and " " not in candidate:
            hosts.add(candidate)
    return hosts


def discover_ipv4_candidates() -> set[str]:
    candidates: set[str] = set()
    for resolver in (
        lambda: socket.gethostbyname_ex(socket.gethostname())[2],
        lambda: [item[4][0] for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)],
        _discover_default_route_ipv4,
    ):
        try:
            resolved = resolver()
        except OSError:
            continue
        for value in resolved:
            if is_usable_ipv4(value):
                candidates.add(value)
    return candidates


def pick_preferred_ipv4(candidates: set[str]) -> str | None:
    if not candidates:
        return None

    def score(value: str) -> tuple[int, str]:
        ip_address = ipaddress.IPv4Address(value)
        if value.startswith("192.168."):
            return (0, value)
        if value.startswith("10."):
            return (1, value)
        if ip_address.is_private:
            return (2, value)
        return (3, value)

    return min(candidates, key=score)


def _discover_default_route_ipv4() -> list[str]:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("8.8.8.8", 80))
        return [sock.getsockname()[0]]


def is_usable_ipv4(value: str) -> bool:
    try:
        ip_address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError:
        return False
    return not ip_address.is_loopback


def replace_host(origin: str, host: str) -> str:
    parsed = urlparse(origin)
    default_port = 443 if parsed.scheme == "https" else 80
    if parsed.port and parsed.port != default_port:
        netloc = f"{host}:{parsed.port}"
    else:
        netloc = host
    return f"{parsed.scheme}://{netloc}"


def sync_env_file(env_path: Path, values: dict[str, str]) -> None:
    env_path.parent.mkdir(parents=True, exist_ok=True)
    existing_lines: list[str] = []
    current = read_env_file(env_path)

    if env_path.exists():
        existing_lines = env_path.read_text(encoding="utf-8").splitlines()

    current.update(values)
    written: set[str] = set()
    output: list[str] = []

    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            output.append(line)
            continue

        key, _ = line.split("=", 1)
        normalized_key = key.strip()
        if normalized_key in values:
            output.append(f"{normalized_key} = {current[normalized_key]}")
            written.add(normalized_key)
        else:
            output.append(line)
            written.add(normalized_key)

    if output and output[-1].strip():
        output.append("")

    for key, value in values.items():
        if key in written:
            continue
        output.append(f"{key} = {value}")

    env_path.write_text("\n".join(output).rstrip() + "\n", encoding="utf-8")


def read_env_file(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        return {}

    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            continue
        key, raw_value = line.split("=", 1)
        values[key.strip()] = raw_value.strip()
    return values


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        raise SystemExit(130)
