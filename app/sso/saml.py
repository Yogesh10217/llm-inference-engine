import logging
from typing import Dict, Any, Tuple
from urllib.parse import urlparse

from onelogin.saml2.auth import OneLogin_Saml2_Auth
from onelogin.saml2.settings import OneLogin_Saml2_Settings
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.sso.models import IdentityProvider, SAMLAssertion

logger = logging.getLogger(__name__)


class SAMLService:
    """
    Handles SAML 2.0 Web Browser SSO Profile and Single Logout (SLO).
    """
    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session

    def _prepare_saml_request(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Converts FastAPI request data into python3-saml expected format.
        """
        url_data = urlparse(request_data['url'])
        return {
            'https': 'on' if url_data.scheme == 'https' else 'off',
            'http_host': url_data.netloc,
            'server_port': url_data.port or (443 if url_data.scheme == 'https' else 80),
            'script_name': url_data.path,
            'get_data': request_data.get('query_params', {}),
            'post_data': request_data.get('form_data', {}),
        }

    def _get_saml_settings(self, provider: IdentityProvider) -> Dict[str, Any]:
        config = provider.configuration
        return {
            "strict": True,
            "debug": True,
            "sp": {
                "entityId": config.get("sp_entity_id"),
                "assertionConsumerService": {
                    "url": config.get("acs_url"),
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
                },
                "singleLogoutService": {
                    "url": config.get("slo_url"),
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
                },
                "NameIDFormat": "urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified",
                "x509cert": config.get("sp_x509cert", ""),
                "privateKey": config.get("sp_private_key", "")
            },
            "idp": {
                "entityId": config.get("idp_entity_id"),
                "singleSignOnService": {
                    "url": config.get("idp_sso_url"),
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
                },
                "singleLogoutService": {
                    "url": config.get("idp_slo_url"),
                    "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
                },
                "x509cert": config.get("idp_x509cert", "")
            },
            "security": {
                "authnRequestsSigned": config.get("sign_authn_requests", False),
                "logoutRequestSigned": config.get("sign_logout_requests", False),
                "logoutResponseSigned": config.get("sign_logout_responses", False),
                "signMetadata": config.get("sign_metadata", False),
                "wantMessagesSigned": config.get("want_messages_signed", False),
                "wantAssertionsSigned": config.get("want_assertions_signed", False),
                "wantAssertionsEncrypted": config.get("want_assertions_encrypted", False),
            }
        }

    async def initiate_login(self, provider: IdentityProvider, request_data: Dict[str, Any], return_to: str = None) -> str:
        """
        Generates the SAML AuthnRequest and returns the redirect URL to the IdP.
        """
        req = self._prepare_saml_request(request_data)
        settings = self._get_saml_settings(provider)
        auth = OneLogin_Saml2_Auth(req, custom_base_path=settings)
        
        # Uses python3-saml to generate the Signed AuthnRequest if configured
        redirect_url = auth.login(return_to=return_to)
        return redirect_url

    async def process_acs(self, provider: IdentityProvider, request_data: Dict[str, Any]) -> Tuple[Dict[str, Any], str, str]:
        """
        Processes the SAML Response (Assertion Consumer Service).
        Validates XML Signatures, decrypts assertions, and extracts claims/NameID.
        """
        req = self._prepare_saml_request(request_data)
        settings = self._get_saml_settings(provider)
        auth = OneLogin_Saml2_Auth(req, custom_base_path=settings)
        
        # This performs comprehensive validation (signatures, conditions, replay prevention natively via request ID)
        auth.process_response()
        
        errors = auth.get_errors()
        if errors:
            reason = auth.get_last_error_reason()
            logger.error(f"SAML ACS Error: {errors} - {reason}")
            raise ValueError(f"SAML Validation failed: {', '.join(errors)}")
            
        if not auth.is_authenticated():
            raise ValueError("SAML Response not authenticated")
            
        # Extract Assertion ID to manually prevent replay attacks on our side
        assertion_id = auth.get_last_assertion_id()
        if assertion_id:
            stmt = select(SAMLAssertion).where(SAMLAssertion.id == assertion_id)
            if (await self.db_session.execute(stmt)).scalar_one_or_none():
                raise ValueError("SAML Assertion replay detected")
                
            from app.sso.session_manager import SessionManager
            now = SessionManager(self.db_session)._now()
            from datetime import timedelta
            self.db_session.add(SAMLAssertion(id=assertion_id, provider_id=provider.id, expires_at=now + timedelta(hours=4)))
            await self.db_session.commit()

        # Extract Claims
        attributes = auth.get_attributes()
        name_id = auth.get_nameid()
        session_index = auth.get_session_index()
        
        # Flatten attributes
        claims = {k: v[0] if len(v) == 1 else v for k, v in attributes.items()}
        
        return claims, name_id, session_index

    async def initiate_logout(self, provider: IdentityProvider, request_data: Dict[str, Any], name_id: str, session_index: str) -> str:
        """
        Generates a SAML LogoutRequest for Single Logout (SLO).
        """
        req = self._prepare_saml_request(request_data)
        settings = self._get_saml_settings(provider)
        auth = OneLogin_Saml2_Auth(req, custom_base_path=settings)
        
        redirect_url = auth.logout(name_id=name_id, session_index=session_index)
        return redirect_url
