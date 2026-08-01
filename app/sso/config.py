from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class SSOConfig(BaseSettings):
    """Configuration for Enterprise SSO features."""
    
    # Global toggles
    sso_enabled: bool = Field(default=False, description="Enable Enterprise SSO features globally")
    oidc_enabled: bool = Field(default=False, description="Enable OIDC provider support")
    saml_enabled: bool = Field(default=False, description="Enable SAML 2.0 provider support")
    scim_enabled: bool = Field(default=False, description="Enable SCIM 2.0 provisioning support")

    # Session Management
    sso_session_absolute_timeout_minutes: int = Field(default=720, description="Absolute timeout for SSO sessions (12 hours)")
    sso_session_idle_timeout_minutes: int = Field(default=60, description="Idle timeout for SSO sessions (1 hour)")
    sso_cookie_name: str = Field(default="llm_engine_sso_session", description="Name of the SSO session cookie")
    sso_cookie_secure: bool = Field(default=True, description="Whether the SSO cookie requires HTTPS")
    
    # Identity Mapping Overrides
    # If these are set, they act as fallback defaults if the IdentityProvider record doesn't specify them
    default_identity_claims: List[str] = Field(
        default=["email", "upn", "preferred_username", "sub", "employee_id"],
        description="Priority order of claims to check for unique user identity"
    )

    # SCIM Configuration
    scim_require_bearer_token: bool = Field(default=True, description="Require a SCIM Bearer token to access SCIM endpoints")
    
    class Config:
        env_prefix = "LLM_SSO_"
