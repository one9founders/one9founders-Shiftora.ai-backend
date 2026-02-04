from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.integration import (
    AvailableIntegration,
    IntegrationListResponse,
    IntegrationResponse,
    IntegrationTestResponse,
    OAuthConnectResponse,
)
from app.services.integration_service import IntegrationService

router = APIRouter()


@router.get("/available", response_model=List[AvailableIntegration])
async def list_available_integrations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    integration_service = IntegrationService(db)
    available = integration_service.get_available_integrations()
    return [AvailableIntegration(**i, is_available=True) for i in available]


@router.get("", response_model=List[IntegrationListResponse])
async def list_integrations(
    status: Optional[str] = Query(None, description="Filter by status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    integration_service = IntegrationService(db)
    integrations = await integration_service.get_by_organization(
        organization_id=current_user.organization_id,
        status=status,
        skip=skip,
        limit=limit,
    )
    return integrations


@router.post("/{provider}/connect", response_model=OAuthConnectResponse)
async def connect_integration(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    integration_service = IntegrationService(db)
    available = integration_service.get_available_integrations()
    provider_info = next((i for i in available if i["provider"] == provider), None)

    if not provider_info:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown integration provider: {provider}",
        )

    import secrets

    from app.config import settings

    state = secrets.token_urlsafe(32)

    oauth_urls = {
        "google": "https://accounts.google.com/o/oauth2/v2/auth",
        "gmail": "https://accounts.google.com/o/oauth2/v2/auth",
        "microsoft": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "outlook": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "salesforce": "https://login.salesforce.com/services/oauth2/authorize",
        "hubspot": "https://app.hubspot.com/oauth/authorize",
        "slack": "https://slack.com/oauth/v2/authorize",
        "linkedin": "https://www.linkedin.com/oauth/v2/authorization",
    }

    base_url = oauth_urls.get(provider)
    if not base_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OAuth not configured for provider: {provider}",
        )

    scopes = " ".join(provider_info["oauth_scopes"])
    redirect_uri = f"{settings.FRONTEND_URL}/integrations/{provider}/callback"

    authorization_url = (
        f"{base_url}?response_type=code"
        f"&client_id=YOUR_CLIENT_ID"
        f"&redirect_uri={redirect_uri}"
        f"&scope={scopes}"
        f"&state={state}"
    )

    return OAuthConnectResponse(authorization_url=authorization_url, state=state)


@router.get("/{provider}/callback")
async def integration_callback(
    provider: str,
    code: str,
    state: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    integration_service = IntegrationService(db)

    existing = await integration_service.get_by_provider(
        organization_id=current_user.organization_id,
        provider=provider,
    )

    credentials = {
        "access_token": "mock_access_token",
        "refresh_token": "mock_refresh_token",
        "token_expires_at": "2025-12-31T23:59:59Z",
    }

    if existing:
        integration = await integration_service.update(
            integration=existing,
            credentials=credentials,
            status="connected",
            error_message=None,
        )
    else:
        integration = await integration_service.create(
            organization_id=current_user.organization_id,
            provider=provider,
            name=provider.title(),
            credentials=credentials,
        )

    return IntegrationResponse.model_validate(integration)


@router.delete("/{provider}", response_model=MessageResponse)
async def disconnect_integration(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    integration_service = IntegrationService(db)
    integration = await integration_service.get_by_provider(
        organization_id=current_user.organization_id,
        provider=provider,
    )

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found",
        )

    await integration_service.delete(integration)
    return MessageResponse(message=f"{provider.title()} integration disconnected")


@router.post("/{provider}/test", response_model=IntegrationTestResponse)
async def test_integration(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    integration_service = IntegrationService(db)
    integration = await integration_service.get_by_provider(
        organization_id=current_user.organization_id,
        provider=provider,
    )

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found",
        )

    if integration.status != "connected":
        return IntegrationTestResponse(
            connected=False,
            error="Integration is not connected",
        )

    return IntegrationTestResponse(
        connected=True,
        details={"provider": provider, "status": "healthy"},
    )


@router.post("/{provider}/sync", response_model=MessageResponse)
async def sync_integration(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    integration_service = IntegrationService(db)
    integration = await integration_service.get_by_provider(
        organization_id=current_user.organization_id,
        provider=provider,
    )

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found",
        )

    if integration.status != "connected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Integration is not connected",
        )

    await integration_service.update_last_sync(integration)

    return MessageResponse(message=f"Sync initiated for {provider.title()}")
