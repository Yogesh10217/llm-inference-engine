# Enterprise Single Sign-On (SSO) & SCIM Provisioning

The LLM Inference Engine provides enterprise-grade Single Sign-On (SSO) and Automated Provisioning (SCIM 2.0).

## Supported Protocols

1. **OpenID Connect (OIDC)**
   - Authorization Code Flow with PKCE
   - Device Authorization Grant (Device Flow)
2. **SAML 2.0**
   - Web Browser SSO Profile (AuthnRequests, signed assertions)
   - Single Logout (SLO)
3. **SCIM 2.0**
   - User Provisioning & Deprovisioning (GET, POST, PUT, PATCH, DELETE)
   - Group Syncing & Bulk Operations

## Architecture

Our authentication middleware stack enforces the following hierarchy:

`API Key` → `JWT` → `SSO Cookie` → `Tenant/Org context` → `RBAC` → `Rate Limit` → `Application`

This allows SSO sessions to seamlessly interoperate with programmatic API keys without conflicts.

## Configuration

SSO features are enabled via environment variables or through the `app/sso/config.py` module.

```ini
SSO_ENABLED=true
OIDC_ENABLED=true
SAML_ENABLED=true
SCIM_ENABLED=true
```

## Identity Mapping & JIT Provisioning

The `IdentityMapper` resolves IdP claims to internal `User` models based on identity claims in this priority:
1. `email`
2. `upn`
3. `preferred_username`
4. `sub`
5. `employee_id`

If the user does not exist in the platform, they are automatically provisioned via Just-In-Time (JIT) provisioning.

## Role Mapping

The `RoleMapper` syncs external IdP groups to local platform roles.

Example Configuration in IdentityProvider Model:
```json
{
  "role_mapping": {
    "groups_claim": "groups",
    "sync_mode": "authoritative",
    "mapping": {
      "idp_admin_group": ["admin"],
      "idp_editor_group": ["editor"]
    }
  }
}
```

*Note: In `authoritative` mode, any local roles not present in the IdP groups claim will be automatically revoked.*

## SCIM 2.0

SCIM 2.0 provisioning is available at `/v1/scim/Users` and requires a dedicated Bearer token. 

- `GET /v1/scim/Users` (Supports pagination)
- `POST /v1/scim/Users` (Creates users)
- `PUT /v1/scim/Users/{id}` (Full update)
- `PATCH /v1/scim/Users/{id}` (Partial update via operations)
- `DELETE /v1/scim/Users/{id}` (Soft/hard delete)
- `POST /v1/scim/Bulk` (Bulk transactions)
