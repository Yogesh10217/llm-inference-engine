import logging
from typing import Dict, Any, List, Optional

from fastapi import APIRouter, Depends, Request, HTTPException, status, Query, Body, Path, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.database import get_db_session
from app.sso.models import IdentityProvider, SCIMToken
from app.sso.oidc import OIDCService
from app.sso.saml import SAMLService
from app.sso.scim import SCIMService
from app.sso.identity_mapper import IdentityMapper
from app.sso.role_mapper import RoleMapper
from app.sso.session_manager import SessionManager
from app.sso.config import SSOConfig
from app.auth.auth_service import AuthService
from app.auth.dependencies import get_current_user
from app.auth.models import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sso", tags=["sso"])
scim_router = APIRouter(prefix="/scim", tags=["scim"])

config = SSOConfig()

async def get_provider(provider_name: str, db: AsyncSession = Depends(get_db_session)) -> IdentityProvider:
    stmt = select(IdentityProvider).where(IdentityProvider.name == provider_name, IdentityProvider.is_active == True)
    provider = (await db.execute(stmt)).scalar_one_or_none()
    if not provider:
        raise HTTPException(status_code=404, detail="Identity provider not found or inactive")
    return provider


@router.get("/login/{provider_name}")
async def sso_login(
    request: Request,
    provider_name: str,
    return_to: str = "/",
    provider: IdentityProvider = Depends(get_provider),
    db: AsyncSession = Depends(get_db_session)
):
    """Initiates SSO login flow for a specific provider."""
    if not config.sso_enabled:
        raise HTTPException(status_code=403, detail="SSO is disabled")

    # In enterprise setups, base URL could be pulled from request or settings
    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/v1/sso/callback/{provider.name}"
    
    if provider.provider_type == "oidc":
        if not config.oidc_enabled:
            raise HTTPException(status_code=403, detail="OIDC is disabled")
        oidc_service = OIDCService(db)
        uri, _ = await oidc_service.initiate_login(provider, redirect_uri)
        return RedirectResponse(uri)
        
    elif provider.provider_type == "saml":
        if not config.saml_enabled:
            raise HTTPException(status_code=403, detail="SAML is disabled")
        saml_service = SAMLService(db)
        # Convert fastapi Request to standard dict for python3-saml
        req_data = {
            "url": str(request.url),
            "query_params": dict(request.query_params),
            "form_data": {}
        }
        uri = await saml_service.initiate_login(provider, req_data, return_to=return_to)
        return RedirectResponse(uri)
        
    raise HTTPException(status_code=400, detail="Unknown provider type")


@router.api_route("/callback/{provider_name}", methods=["GET", "POST"])
async def sso_callback(
    request: Request,
    provider_name: str,
    response: Response,
    state: str = Query(None),
    code: str = Query(None),
    provider: IdentityProvider = Depends(get_provider),
    db: AsyncSession = Depends(get_db_session)
):
    """Handles callback from IdP (OIDC Code Exchange or SAML ACS)."""
    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/v1/sso/callback/{provider.name}"
    
    claims = {}
    subject_id = None
    external_session_id = None
    
    try:
        if provider.provider_type == "oidc":
            if not code or not state:
                raise ValueError("Missing code or state")
            oidc_service = OIDCService(db)
            claims = await oidc_service.process_callback(provider, str(request.url), state, redirect_uri)
            subject_id = claims.get("sub")
            
        elif provider.provider_type == "saml":
            saml_service = SAMLService(db)
            form_data = await request.form()
            req_data = {
                "url": str(request.url),
                "query_params": dict(request.query_params),
                "form_data": dict(form_data)
            }
            claims, subject_id, external_session_id = await saml_service.process_acs(provider, req_data)
            
        if not subject_id:
            raise ValueError("No subject ID found in IdP response")
            
        # Map Identity
        identity_mapper = IdentityMapper(db)
        user = await identity_mapper.resolve_user(provider, claims, subject_id)
        
        # Map Roles
        role_mapper = RoleMapper(db)
        await role_mapper.sync_roles(user, provider, claims)
        
        # Create Session
        session_manager = SessionManager(db)
        sso_session = await session_manager.create_session(
            user, provider, external_session_id, ip_address=request.client.host, user_agent=request.headers.get("user-agent")
        )
        
        # Set secure cookie
        response.set_cookie(
            key=config.sso_cookie_name,
            value=sso_session.id,
            secure=config.sso_cookie_secure,
            httponly=True,
            samesite="lax",
            max_age=config.sso_session_absolute_timeout_minutes * 60
        )
        
        await AuthService.log_audit_event(
            db, action="login", actor_id=user.id, category="security", ip_address=request.client.host, details=f"SSO Login via {provider.name}"
        )
        
        return RedirectResponse(url="/")
        
    except Exception as e:
        logger.error(f"SSO Callback Error: {e}", exc_info=True)
        await AuthService.log_audit_event(
            db, action="failed_authentication", category="security", severity="warning", ip_address=request.client.host, details=f"SSO Failed: {str(e)}"
        )
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/logout")
async def sso_logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session)
):
    """Logout endpoint."""
    sso_cookie = request.cookies.get(config.sso_cookie_name)
    if sso_cookie:
        session_manager = SessionManager(db)
        sso_session = await session_manager.get_valid_session(sso_cookie)
        if sso_session:
            await session_manager.revoke_session(sso_cookie)
            await AuthService.log_audit_event(
                db, action="logout", actor_id=sso_session.user_id, category="security", ip_address=request.client.host
            )
        response.delete_cookie(config.sso_cookie_name)
    return {"message": "Logged out successfully"}


# -----------------------------------------------------------------------------
# SCIM 2.0 Endpoints
# -----------------------------------------------------------------------------

async def verify_scim_token(request: Request, db: AsyncSession = Depends(get_db_session)) -> IdentityProvider:
    if not config.scim_enabled:
        raise HTTPException(status_code=404, detail="SCIM is disabled")
    if not config.scim_require_bearer_token:
        # For testing only, insecure.
        return (await db.execute(select(IdentityProvider).limit(1))).scalar_one_or_none()
        
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Bearer token")
        
    token = auth_header.split(" ")[1]
    
    # We should properly hash and verify the token here using password_service
    # Assuming token format: 'scim_<prefix>_<secret>'
    parts = token.split("_")
    if len(parts) != 3:
         raise HTTPException(status_code=401, detail="Invalid token format")
         
    prefix = parts[1]
    stmt = select(SCIMToken).where(SCIMToken.prefix == prefix, SCIMToken.revoked_at.is_(None))
    scim_token = (await db.execute(stmt)).scalar_one_or_none()
    
    if not scim_token:
        raise HTTPException(status_code=401, detail="Token not found or revoked")
        
    from app.auth.password_service import PasswordService
    if not PasswordService.verify_password(token, scim_token.hashed_token):
        raise HTTPException(status_code=401, detail="Invalid token")
        
    provider = (await db.execute(select(IdentityProvider).where(IdentityProvider.id == scim_token.provider_id))).scalar_one()
    
    # Audit log
    await AuthService.log_audit_event(db, action="scim_access", category="provisioning", ip_address=request.client.host, details=f"SCIM Access via token {prefix}")
    
    return provider


@scim_router.get("/Users")
async def scim_get_users(
    startIndex: int = Query(1),
    count: int = Query(100),
    filter: Optional[str] = Query(None),
    provider: IdentityProvider = Depends(verify_scim_token),
    db: AsyncSession = Depends(get_db_session)
):
    scim = SCIMService(db)
    return await scim.get_users(startIndex, count, filter)


@scim_router.post("/Users", status_code=201)
async def scim_create_user(
    data: Dict[str, Any] = Body(...),
    provider: IdentityProvider = Depends(verify_scim_token),
    db: AsyncSession = Depends(get_db_session)
):
    scim = SCIMService(db)
    res = await scim.create_user(provider, data)
    await AuthService.log_audit_event(db, action="provision_user", category="provisioning", details=f"Created {res['userName']}")
    return res


@scim_router.put("/Users/{user_id}")
async def scim_update_user(
    user_id: str = Path(...),
    data: Dict[str, Any] = Body(...),
    provider: IdentityProvider = Depends(verify_scim_token),
    db: AsyncSession = Depends(get_db_session)
):
    scim = SCIMService(db)
    return await scim.update_user(user_id, data)


@scim_router.patch("/Users/{user_id}")
async def scim_patch_user(
    user_id: str = Path(...),
    data: Dict[str, Any] = Body(...),
    provider: IdentityProvider = Depends(verify_scim_token),
    db: AsyncSession = Depends(get_db_session)
):
    scim = SCIMService(db)
    return await scim.patch_user(user_id, data.get("Operations", []))


@scim_router.delete("/Users/{user_id}", status_code=204)
async def scim_delete_user(
    user_id: str = Path(...),
    provider: IdentityProvider = Depends(verify_scim_token),
    db: AsyncSession = Depends(get_db_session)
):
    scim = SCIMService(db)
    await scim.delete_user(user_id)
    await AuthService.log_audit_event(db, action="delete_user", category="provisioning", details=f"Deleted user {user_id}")


@scim_router.post("/Bulk")
async def scim_bulk(
    data: Dict[str, Any] = Body(...),
    provider: IdentityProvider = Depends(verify_scim_token),
    db: AsyncSession = Depends(get_db_session)
):
    scim = SCIMService(db)
    return await scim.process_bulk(provider, data)
