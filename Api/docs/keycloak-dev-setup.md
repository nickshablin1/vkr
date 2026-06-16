# Keycloak Dev Setup

This repository now includes a reproducible local Keycloak setup for the OIDC flow used by the web UI.

## Defaults

- Admin console: `http://localhost:8080`
- Admin credentials: `admin` / `admin`
- Realm: `voice`
- Client ID: `voice-api`
- Client type: OpenID Connect confidential
- Standard Flow: enabled
- Redirect URI: `http://localhost:8000/auth/callback`
- Post logout redirect URI: `http://localhost:8000`
- Test user: `voice.test`
- Test password: `VoiceTest123`

## Start Keycloak

```powershell
docker compose -f docker-compose.keycloak.yml up -d
```

The compose file imports `infra/keycloak/realm-voice.json` on startup, so the realm, client and test user are created automatically.

## Sync Application Env

```powershell
.venv\Scripts\python.exe scripts\setup_keycloak.py
```

The script is idempotent:

- starts Keycloak through Docker Compose if it is not reachable
- creates or updates the `voice` realm
- creates or updates the confidential `voice-api` client
- adds localhost, loopback and the current LAN IP to the client redirect/web origins
- creates or updates the `voice.test` user and password
- writes `KC_*` and `SESSION_SECRET_KEY` values into `app/.env` without overwriting the existing DB settings

For browser redirects, the app now reuses the current request host and the Keycloak port from `KC_URL`. That means both `http://localhost:8000` and `http://<LAN-IP>:8000` can use the same OIDC flow as long as the Keycloak client has been synced with `scripts/setup_keycloak.py`.
