import asyncio
import base64
import hashlib
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

import httpx
import jwt
from jwt import PyJWKClient
from authlib.integrations.httpx_client import AsyncOAuth2Client
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.sso.models import IdentityProvider, OIDCState

logger = logging.getLogger(__name__)


class JWKSManager:
    """
    Fetches, caches, and refreshes JWKS (JSON Web Key Sets) for OIDC providers.

    Behaviour:
    - JWKS is cached with a configurable TTL (default 3600 seconds).
    - If a ``kid`` is not found in the cached keyset, the JWKS is refreshed
      exactly once before raising an error (key rotation support).
    - If the JWKS endpoint is unreachable, cached keys are returned when still
      within their TTL.  A metric counter is incremented on every refresh
      attempt and on every failure.
    """

    def __init__(self, cache_ttl_seconds: int = 3600):
        self.cache_ttl_seconds = cache_ttl_seconds
        # provider_id -> {"client": PyJWKClient, "fetched_at": float, "keys": dict}
        self._cache: Dict[str, Dict[str, Any]] = {}
        # Operational counters exposed to the metrics layer
        self.jwks_refresh_count: int = 0
        self.jwks_failure_count: int = 0

    def _get_client(self, jwks_uri: str, provider_id: str) -> PyJWKClient:
        """Return a ``PyJWKClient`` for the provider, creating one if absent."""
        entry = self._cache.get(provider_id)
        if entry and entry.get("jwks_uri") == jwks_uri:
            return entry["client"]
        client = PyJWKClient(jwks_uri, cache_jwk_set=True, lifespan=self.cache_ttl_seconds)
        self._cache[provider_id] = {
            "client": client,
            "jwks_uri": jwks_uri,
            "fetched_at": time.monotonic(),
        }
        return client

    def get_signing_key(self, token: str, jwks_uri: str, provider_id: str) -> Any:
        """
        Return the signing key matching the ``kid`` in *token*.

        If the ``kid`` is not present in the cached keyset the JWKS is
        refreshed exactly once before the error is propagated.
        """
        client = self._get_client(jwks_uri, provider_id)
        try:
            self.jwks_refresh_count += 1
            return client.get_signing_key_from_jwt(token)
        except jwt.exceptions.PyJWKClientError:
            # kid not found — attempt one forced refresh for key rotation
            logger.info("kid not found in cached JWKS for provider %s; refreshing", provider_id)
            try:
                client = PyJWKClient(jwks_uri, cache_jwk_set=True, lifespan=self.cache_ttl_seconds)
                self._cache[provider_id] = {
                    "client": client,
                    "jwks_uri": jwks_uri,
                    "fetched_at": time.monotonic(),
                }
                self.jwks_refresh_count += 1
                return client.get_signing_key_from_jwt(token)
            except Exception as exc:
                self.jwks_failure_count += 1
                logger.error("JWKS refresh failed for provider %s: %s", provider_id, exc)
                raise
        except Exception as exc:
            self.jwks_failure_count += 1
            logger.error("JWKS fetch failed for provider %s: %s", provider_id, exc)
            raise


# Module-level singleton so the cache persists across requests.
_jwks_manager = JWKSManager()


class DeviceFlowError(Exception):
    """Raised when the OAuth 2.0 Device Authorization Grant fails."""

    def __init__(self, error_code: str, description: str = ""):
        self.error_code = error_code
        self.description = description
        super().__init__(f"{error_code}: {description}")


class OIDCService:
    """
    Handles OpenID Connect flows:
    - Authorization Code Flow with PKCE (S256)
    - Device Authorization Grant (RFC 8628)
    """

    def __init__(self, db_session: AsyncSession, jwks_manager: Optional[JWKSManager] = None):
        self.db_session = db_session
        self.jwks = jwks_manager or _jwks_manager

    async def _get_client(self, provider: IdentityProvider) -> AsyncOAuth2Client:
        config = provider.configuration
        return AsyncOAuth2Client(
            config.get("client_id"),
            config.get("client_secret"),
            scope=config.get("scope", "openid profile email"),
        )

    # ------------------------------------------------------------------
    # Authorization Code Flow with PKCE
    # ------------------------------------------------------------------

    async def initiate_login(
        self, provider: IdentityProvider, redirect_uri: str
    ) -> Tuple[str, OIDCState]:
        """
        Initiates the OIDC Authorization Code Flow.
        Generates state, nonce, and PKCE challenge (S256).
        """
        client = await self._get_client(provider)
        config = provider.configuration
        authorization_endpoint = config.get("authorization_endpoint")

        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        code_verifier = secrets.token_urlsafe(64)

        # PKCE S256
        code_challenge = (
            base64.urlsafe_b64encode(
                hashlib.sha256(code_verifier.encode("ascii")).digest()
            )
            .decode("ascii")
            .rstrip("=")
        )

        uri, _ = client.create_authorization_url(
            authorization_endpoint,
            redirect_uri=redirect_uri,
            state=state,
            nonce=nonce,
            code_challenge=code_challenge,
            code_challenge_method="S256",
        )

        # Store state in DB to prevent CSRF
        now = datetime.now(timezone.utc)

        oidc_state = OIDCState(
            state=state,
            nonce=nonce,
            code_verifier=code_verifier,
            provider_id=provider.id,
            expires_at=now + timedelta(minutes=15),
        )
        self.db_session.add(oidc_state)
        await self.db_session.commit()

        return uri, oidc_state

    async def process_callback(
        self,
        provider: IdentityProvider,
        url: str,
        state: str,
        redirect_uri: str,
    ) -> Dict[str, Any]:
        """
        Exchanges the authorization code for tokens, then validates and
        returns the ID-token claims.

        Validation performed on the ``id_token``:
        - Signature via the provider's JWKS
        - ``kid`` header match
        - ``iss`` (issuer)
        - ``aud`` (audience / client_id)
        - ``exp`` (expiry)
        - ``nbf`` (not-before)
        - ``nonce`` (must match the stored OIDCState nonce)
        """
        # 1. Validate State ------------------------------------------------
        stmt = select(OIDCState).where(OIDCState.state == state)
        result = await self.db_session.execute(stmt)
        oidc_state = result.scalar_one_or_none()

        if not oidc_state:
            raise ValueError("Invalid or expired state parameter")

        now = datetime.now(timezone.utc)
        if now > oidc_state.expires_at:
            await self.db_session.delete(oidc_state)
            await self.db_session.commit()
            raise ValueError("State parameter expired")

        # 2. Token Exchange ------------------------------------------------
        client = await self._get_client(provider)
        config = provider.configuration
        token_endpoint = config.get("token_endpoint")

        token = await client.fetch_token(
            token_endpoint,
            authorization_response=url,
            redirect_uri=redirect_uri,
            code_verifier=oidc_state.code_verifier,
        )

        # 3. Validate & decode the id_token --------------------------------
        id_token_raw = token.get("id_token")
        claims: Optional[Dict[str, Any]] = None

        if id_token_raw:
            jwks_uri = config.get("jwks_uri")
            issuer = config.get("issuer")
            client_id = config.get("client_id")

            if not jwks_uri:
                raise ValueError(
                    "Provider configuration missing 'jwks_uri'; "
                    "cannot validate id_token signature"
                )

            # Fetch signing key (handles caching + key-rotation refresh)
            signing_key = self.jwks.get_signing_key(
                id_token_raw, jwks_uri, provider.id
            )

            # Strict decode with full validation
            claims = jwt.decode(
                id_token_raw,
                signing_key.key,
                algorithms=config.get("id_token_signing_alg", ["RS256"]),
                audience=client_id,
                issuer=issuer,
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_nbf": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
            )

            # Nonce validation (OIDC Core §3.1.3.7, step 11)
            token_nonce = claims.get("nonce")
            if token_nonce != oidc_state.nonce:
                raise ValueError(
                    "Nonce mismatch: id_token nonce does not match the "
                    "stored authorization request nonce"
                )

        # 4. Fallback to UserInfo endpoint ---------------------------------
        if not claims:
            userinfo_endpoint = config.get("userinfo_endpoint")
            if userinfo_endpoint:
                resp = await client.get(userinfo_endpoint, token=token)
                claims = resp.json()

        if not claims:
            raise ValueError(
                "Failed to obtain user claims from either id_token or "
                "userinfo endpoint"
            )

        # 5. Clean up state ------------------------------------------------
        await self.db_session.delete(oidc_state)
        await self.db_session.commit()

        return claims

    # ------------------------------------------------------------------
    # OAuth 2.0 Device Authorization Grant (RFC 8628)
    # ------------------------------------------------------------------

    async def initiate_device_flow(
        self, provider: IdentityProvider
    ) -> Dict[str, Any]:
        """
        Initiates the OAuth 2.0 Device Authorization Grant by sending a POST
        to the provider's ``device_authorization_endpoint``.

        Returns the standard Device Authorization Response fields:
        ``device_code``, ``user_code``, ``verification_uri``,
        ``verification_uri_complete`` (optional), ``expires_in``, ``interval``.
        """
        config = provider.configuration
        device_endpoint = config.get("device_authorization_endpoint")
        if not device_endpoint:
            raise ValueError("Provider does not support Device Flow")

        client_id = config.get("client_id")
        scope = config.get("scope", "openid profile email")

        async with httpx.AsyncClient() as http_client:
            resp = await http_client.post(
                device_endpoint,
                data={"client_id": client_id, "scope": scope},
                headers={"Accept": "application/json"},
            )

        if resp.status_code != 200:
            raise DeviceFlowError(
                "device_authorization_failed",
                f"HTTP {resp.status_code}: {resp.text}",
            )

        data = resp.json()
        required_fields = ("device_code", "user_code", "verification_uri", "expires_in")
        for field in required_fields:
            if field not in data:
                raise DeviceFlowError(
                    "invalid_response",
                    f"Device authorization response missing '{field}'",
                )

        return data

    async def poll_device_token(
        self,
        provider: IdentityProvider,
        device_code: str,
        interval: int = 5,
        expires_in: int = 1800,
        max_poll_seconds: int = 1800,
    ) -> Dict[str, Any]:
        """
        Polls the token endpoint for the Device Authorization Grant (RFC 8628).

        Honours the server-provided ``interval`` and enforces a maximum
        polling duration.  Handles the standard error codes:
        - ``authorization_pending`` — continue polling
        - ``slow_down`` — increase interval by 5 seconds
        - ``access_denied`` — user denied, raise immediately
        - ``expired_token`` — device code expired, raise immediately
        """
        config = provider.configuration
        token_endpoint = config.get("token_endpoint")
        client_id = config.get("client_id")
        client_secret = config.get("client_secret", "")

        current_interval = max(interval, 1)
        deadline = time.monotonic() + min(expires_in, max_poll_seconds)

        async with httpx.AsyncClient() as http_client:
            while time.monotonic() < deadline:
                await asyncio.sleep(current_interval)

                resp = await http_client.post(
                    token_endpoint,
                    data={
                        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                        "device_code": device_code,
                        "client_id": client_id,
                        "client_secret": client_secret,
                    },
                    headers={"Accept": "application/json"},
                )

                body = resp.json()

                if resp.status_code == 200 and "access_token" in body:
                    logger.info(
                        "Device flow completed successfully for provider %s",
                        provider.name,
                    )
                    return body

                error = body.get("error", "")
                error_description = body.get("error_description", "")

                if error == "authorization_pending":
                    continue

                if error == "slow_down":
                    current_interval += 5
                    continue

                if error == "access_denied":
                    logger.warning(
                        "Device flow denied by user for provider %s",
                        provider.name,
                    )
                    raise DeviceFlowError("access_denied", error_description)

                if error == "expired_token":
                    logger.warning(
                        "Device code expired for provider %s", provider.name
                    )
                    raise DeviceFlowError("expired_token", error_description)

                # Unknown error
                raise DeviceFlowError(error or "unknown_error", error_description)

        raise DeviceFlowError(
            "expired_token",
            "Maximum polling duration exceeded without authorization",
        )
