"""Tests for app.sso.oidc — JWKS validation, Device Flow, and Authorization Code Flow."""
import asyncio
import json
import time
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

from app.sso.oidc import OIDCService, JWKSManager, DeviceFlowError
from app.sso.models import IdentityProvider, OIDCState
from sqlalchemy.future import select


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_provider(**overrides) -> IdentityProvider:
    defaults = dict(
        id="idp-oidc-test",
        name="test-oidc-provider",
        provider_type="oidc",
        is_active=True,
        configuration={
            "client_id": "test_client_id",
            "client_secret": "test_secret",
            "authorization_endpoint": "https://idp.example.com/authorize",
            "token_endpoint": "https://idp.example.com/token",
            "userinfo_endpoint": "https://idp.example.com/userinfo",
            "jwks_uri": "https://idp.example.com/.well-known/jwks.json",
            "issuer": "https://idp.example.com",
            "device_authorization_endpoint": "https://idp.example.com/device",
            "scope": "openid profile email",
            "id_token_signing_alg": ["RS256"],
        },
    )
    defaults.update(overrides)
    return IdentityProvider(**defaults)


# ---------------------------------------------------------------------------
# JWKS Manager
# ---------------------------------------------------------------------------

class TestJWKSManager:
    def test_jwks_refresh_count_starts_at_zero(self):
        mgr = JWKSManager()
        assert mgr.jwks_refresh_count == 0
        assert mgr.jwks_failure_count == 0

    def test_cache_ttl_is_configurable(self):
        mgr = JWKSManager(cache_ttl_seconds=120)
        assert mgr.cache_ttl_seconds == 120


# ---------------------------------------------------------------------------
# initiate_login (Authorization Code + PKCE)
# ---------------------------------------------------------------------------

class TestInitiateLogin:
    @pytest.mark.asyncio
    async def test_creates_oidc_state_in_db(self, db_session):
        provider = _make_provider()
        db_session.add(provider)
        await db_session.commit()

        service = OIDCService(db_session)
        uri, oidc_state = await service.initiate_login(provider, "https://app/callback")

        assert "state=" in uri
        assert "code_challenge=" in uri
        assert "code_challenge_method=S256" in uri
        assert oidc_state.nonce is not None
        assert oidc_state.code_verifier is not None

        # Confirm persisted
        stmt = select(OIDCState).where(OIDCState.state == oidc_state.state)
        row = (await db_session.execute(stmt)).scalar_one_or_none()
        assert row is not None
        assert row.provider_id == provider.id


# ---------------------------------------------------------------------------
# process_callback — strict JWKS validation
# ---------------------------------------------------------------------------

class TestProcessCallback:
    @pytest.mark.asyncio
    async def test_rejects_invalid_state(self, db_session):
        provider = _make_provider()
        db_session.add(provider)
        await db_session.commit()

        service = OIDCService(db_session)
        with pytest.raises(ValueError, match="Invalid or expired state"):
            await service.process_callback(
                provider, "https://app/callback?code=abc", "bad_state", "https://app/callback"
            )

    @pytest.mark.asyncio
    async def test_rejects_expired_state(self, db_session):
        provider = _make_provider()
        db_session.add(provider)
        await db_session.flush()

        expired = OIDCState(
            state="expired_state",
            nonce="n",
            code_verifier="v",
            provider_id=provider.id,
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        db_session.add(expired)
        await db_session.commit()

        service = OIDCService(db_session)
        with pytest.raises(ValueError, match="State parameter expired"):
            await service.process_callback(
                provider, "https://app/callback?code=abc", "expired_state", "https://app/callback"
            )

    @pytest.mark.asyncio
    async def test_rejects_missing_jwks_uri(self, db_session):
        """If provider config lacks jwks_uri, callback should fail with a clear error."""
        config = _make_provider().configuration.copy()
        del config["jwks_uri"]
        provider = _make_provider(id="idp-no-jwks", name="no-jwks", configuration=config)
        db_session.add(provider)
        await db_session.flush()

        state = OIDCState(
            state="good_state",
            nonce="n",
            code_verifier="v",
            provider_id=provider.id,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        db_session.add(state)
        await db_session.commit()

        service = OIDCService(db_session)

        mock_token = {"id_token": "some.jwt.token"}
        with patch.object(service, "_get_client") as mock_gc:
            mock_client = AsyncMock()
            mock_client.fetch_token = AsyncMock(return_value=mock_token)
            mock_gc.return_value = mock_client

            with pytest.raises(ValueError, match="jwks_uri"):
                await service.process_callback(
                    provider, "https://app/callback?code=abc", "good_state", "https://app/callback"
                )


# ---------------------------------------------------------------------------
# Device Flow
# ---------------------------------------------------------------------------

class TestDeviceFlow:
    @pytest.mark.asyncio
    async def test_rejects_provider_without_device_endpoint(self, db_session):
        config = _make_provider().configuration.copy()
        del config["device_authorization_endpoint"]
        provider = _make_provider(id="idp-no-dev", name="no-dev", configuration=config)

        service = OIDCService(db_session)
        with pytest.raises(ValueError, match="does not support Device Flow"):
            await service.initiate_device_flow(provider)

    @pytest.mark.asyncio
    async def test_initiate_device_flow_calls_real_endpoint(self, db_session):
        provider = _make_provider()

        service = OIDCService(db_session)

        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = {
            "device_code": "dc_real",
            "user_code": "ABCD-EFGH",
            "verification_uri": "https://idp.example.com/device",
            "expires_in": 1800,
            "interval": 5,
        }

        with patch("app.sso.oidc.httpx.AsyncClient") as mock_http:
            mock_ctx = AsyncMock()
            mock_ctx.post = AsyncMock(return_value=fake_resp)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=False)

            result = await service.initiate_device_flow(provider)

        assert result["device_code"] == "dc_real"
        assert result["user_code"] == "ABCD-EFGH"
        assert result["verification_uri"] == "https://idp.example.com/device"

    @pytest.mark.asyncio
    async def test_poll_device_token_access_denied(self, db_session):
        """access_denied should raise DeviceFlowError immediately."""
        provider = _make_provider()
        service = OIDCService(db_session)

        denied_resp = MagicMock()
        denied_resp.status_code = 400
        denied_resp.json.return_value = {
            "error": "access_denied",
            "error_description": "User denied",
        }

        with patch("app.sso.oidc.httpx.AsyncClient") as mock_http:
            mock_ctx = AsyncMock()
            mock_ctx.post = AsyncMock(return_value=denied_resp)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=False)

            with patch("app.sso.oidc.asyncio.sleep", new_callable=AsyncMock):
                with pytest.raises(DeviceFlowError) as exc_info:
                    await service.poll_device_token(provider, "dc_test", interval=1, expires_in=10)
                assert exc_info.value.error_code == "access_denied"

    @pytest.mark.asyncio
    async def test_poll_device_token_slow_down_increases_interval(self, db_session):
        """slow_down response should increase the polling interval by 5s."""
        provider = _make_provider()
        service = OIDCService(db_session)

        call_count = 0

        async def _mock_post(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            resp = MagicMock()
            if call_count == 1:
                resp.status_code = 400
                resp.json.return_value = {"error": "slow_down"}
            else:
                resp.status_code = 200
                resp.json.return_value = {"access_token": "tok_ok"}
            return resp

        sleep_intervals = []

        async def _mock_sleep(seconds):
            sleep_intervals.append(seconds)

        with patch("app.sso.oidc.httpx.AsyncClient") as mock_http:
            mock_ctx = AsyncMock()
            mock_ctx.post = _mock_post
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=False)

            with patch("app.sso.oidc.asyncio.sleep", side_effect=_mock_sleep):
                result = await service.poll_device_token(
                    provider, "dc_test", interval=2, expires_in=60
                )

        assert result["access_token"] == "tok_ok"
        # First call uses interval=2, after slow_down it becomes 7
        assert sleep_intervals[0] == 2
        assert sleep_intervals[1] == 7  # 2 + 5


# ---------------------------------------------------------------------------
# Verify no verify_signature=False anywhere in oidc.py
# ---------------------------------------------------------------------------

class TestNoInsecureDecoding:
    def test_no_verify_signature_false_in_source(self):
        import inspect
        from app.sso import oidc
        source = inspect.getsource(oidc)
        assert "verify_signature" not in source or "True" in source.split("verify_signature")[1][:20]
        assert 'verify_signature": False' not in source
        assert "verify_signature\": False" not in source
