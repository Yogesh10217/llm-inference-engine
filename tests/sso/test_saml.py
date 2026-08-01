"""Tests for app.sso.saml — SAML 2.0 settings, request preparation, and replay prevention."""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta, timezone

from app.sso.saml import SAMLService
from app.sso.models import IdentityProvider, SAMLAssertion
from sqlalchemy.future import select


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_saml_provider(**overrides) -> IdentityProvider:
    defaults = dict(
        id="idp-saml-test",
        name="test-saml-provider",
        provider_type="saml",
        is_active=True,
        configuration={
            "sp_entity_id": "https://app.example.com/saml/metadata",
            "acs_url": "https://app.example.com/saml/acs",
            "slo_url": "https://app.example.com/saml/slo",
            "sp_x509cert": "",
            "sp_private_key": "",
            "idp_entity_id": "https://idp.example.com",
            "idp_sso_url": "https://idp.example.com/sso",
            "idp_slo_url": "https://idp.example.com/slo",
            "idp_x509cert": "",
            "sign_authn_requests": False,
            "sign_logout_requests": False,
            "sign_logout_responses": False,
            "sign_metadata": False,
            "want_messages_signed": False,
            "want_assertions_signed": False,
            "want_assertions_encrypted": False,
        },
    )
    defaults.update(overrides)
    return IdentityProvider(**defaults)


# ---------------------------------------------------------------------------
# Settings Construction
# ---------------------------------------------------------------------------

class TestSAMLSettingsConstruction:
    def test_settings_contain_correct_sp_entity_id(self):
        provider = _make_saml_provider()
        service = SAMLService.__new__(SAMLService)
        settings = service._get_saml_settings(provider)

        assert settings["sp"]["entityId"] == "https://app.example.com/saml/metadata"
        assert settings["idp"]["entityId"] == "https://idp.example.com"
        assert settings["strict"] is True

    def test_security_settings_are_mapped(self):
        provider = _make_saml_provider()
        provider.configuration["want_assertions_signed"] = True
        service = SAMLService.__new__(SAMLService)
        settings = service._get_saml_settings(provider)

        assert settings["security"]["wantAssertionsSigned"] is True


# ---------------------------------------------------------------------------
# Request Preparation
# ---------------------------------------------------------------------------

class TestRequestPreparation:
    def test_https_detection(self):
        service = SAMLService.__new__(SAMLService)
        prepared = service._prepare_saml_request({
            "url": "https://app.example.com/saml/acs?foo=bar",
            "query_params": {"foo": "bar"},
            "form_data": {},
        })
        assert prepared["https"] == "on"
        assert prepared["http_host"] == "app.example.com"

    def test_http_detection(self):
        service = SAMLService.__new__(SAMLService)
        prepared = service._prepare_saml_request({
            "url": "http://localhost:8000/saml/acs",
            "query_params": {},
            "form_data": {},
        })
        assert prepared["https"] == "off"


# ---------------------------------------------------------------------------
# Replay Attack Prevention
# ---------------------------------------------------------------------------

class TestReplayPrevention:
    @pytest.mark.asyncio
    async def test_duplicate_assertion_id_is_rejected(self, db_session):
        """If a SAML assertion ID has already been processed, raise ValueError."""
        provider = _make_saml_provider()
        db_session.add(provider)
        await db_session.flush()

        # Store a previously-seen assertion
        assertion = SAMLAssertion(
            id="dup-assertion-id",
            provider_id=provider.id,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=4),
        )
        db_session.add(assertion)
        await db_session.commit()

        service = SAMLService(db_session)

        # Mock python3-saml Auth
        mock_auth = MagicMock()
        mock_auth.process_response.return_value = None
        mock_auth.get_errors.return_value = []
        mock_auth.is_authenticated.return_value = True
        mock_auth.get_last_assertion_id.return_value = "dup-assertion-id"
        mock_auth.get_attributes.return_value = {"email": ["test@example.com"]}
        mock_auth.get_nameid.return_value = "test@example.com"
        mock_auth.get_session_index.return_value = "session-idx"

        with patch("app.sso.saml.OneLogin_Saml2_Auth", return_value=mock_auth):
            with pytest.raises(ValueError, match="replay detected"):
                await service.process_acs(
                    provider,
                    {
                        "url": "https://app.example.com/saml/acs",
                        "query_params": {},
                        "form_data": {"SAMLResponse": "base64data"},
                    },
                )

    @pytest.mark.asyncio
    async def test_new_assertion_id_is_stored(self, db_session):
        """A fresh assertion ID should be stored in the SAMLAssertion table."""
        provider = _make_saml_provider(id="idp-saml-new", name="new-saml")
        db_session.add(provider)
        await db_session.commit()

        service = SAMLService(db_session)

        mock_auth = MagicMock()
        mock_auth.process_response.return_value = None
        mock_auth.get_errors.return_value = []
        mock_auth.is_authenticated.return_value = True
        mock_auth.get_last_assertion_id.return_value = "new-assertion-id"
        mock_auth.get_attributes.return_value = {"email": ["new@example.com"]}
        mock_auth.get_nameid.return_value = "new@example.com"
        mock_auth.get_session_index.return_value = "si"

        with patch("app.sso.saml.OneLogin_Saml2_Auth", return_value=mock_auth):
            claims, name_id, session_idx = await service.process_acs(
                provider,
                {
                    "url": "https://app.example.com/saml/acs",
                    "query_params": {},
                    "form_data": {"SAMLResponse": "base64data"},
                },
            )

        assert name_id == "new@example.com"

        stmt = select(SAMLAssertion).where(SAMLAssertion.id == "new-assertion-id")
        stored = (await db_session.execute(stmt)).scalar_one_or_none()
        assert stored is not None


# ---------------------------------------------------------------------------
# Validation Failures
# ---------------------------------------------------------------------------

class TestValidationFailures:
    @pytest.mark.asyncio
    async def test_saml_validation_error_raises(self, db_session):
        """python3-saml validation errors should propagate as ValueError."""
        provider = _make_saml_provider(id="idp-saml-err", name="err-saml")
        db_session.add(provider)
        await db_session.commit()

        service = SAMLService(db_session)

        mock_auth = MagicMock()
        mock_auth.process_response.return_value = None
        mock_auth.get_errors.return_value = ["invalid_response"]
        mock_auth.get_last_error_reason.return_value = "Signature validation failed"

        with patch("app.sso.saml.OneLogin_Saml2_Auth", return_value=mock_auth):
            with pytest.raises(ValueError, match="SAML Validation failed"):
                await service.process_acs(
                    provider,
                    {
                        "url": "https://app.example.com/saml/acs",
                        "query_params": {},
                        "form_data": {},
                    },
                )

    @pytest.mark.asyncio
    async def test_unauthenticated_response_raises(self, db_session):
        """If auth.is_authenticated() is False, should raise ValueError."""
        provider = _make_saml_provider(id="idp-saml-unauth", name="unauth-saml")
        db_session.add(provider)
        await db_session.commit()

        service = SAMLService(db_session)

        mock_auth = MagicMock()
        mock_auth.process_response.return_value = None
        mock_auth.get_errors.return_value = []
        mock_auth.is_authenticated.return_value = False

        with patch("app.sso.saml.OneLogin_Saml2_Auth", return_value=mock_auth):
            with pytest.raises(ValueError, match="not authenticated"):
                await service.process_acs(
                    provider,
                    {
                        "url": "https://app.example.com/saml/acs",
                        "query_params": {},
                        "form_data": {},
                    },
                )
