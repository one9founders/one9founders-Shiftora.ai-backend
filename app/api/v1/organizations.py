from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_admin_user, get_current_user, get_db
from app.models.user import User
from app.schemas.organization import OrganizationResponse, OrganizationUpdate, UsageResponse
from app.services.org_service import OrganizationService

router = APIRouter()


@router.get("/me", response_model=OrganizationResponse)
async def get_current_organization(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    org_service = OrganizationService(db)
    org = await org_service.get_by_id(current_user.organization_id)

    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    return org


@router.patch("/me", response_model=OrganizationResponse)
async def update_current_organization(
    request: OrganizationUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    org_service = OrganizationService(db)
    org = await org_service.get_by_id(current_user.organization_id)

    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    updated_org = await org_service.update(
        org=org,
        name=request.name,
        logo_url=request.logo_url,
        settings=request.settings,
        description=request.description,
    )

    return updated_org


@router.get("/me/usage", response_model=UsageResponse)
async def get_organization_usage(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    org_service = OrganizationService(db)
    usage = await org_service.get_usage(current_user.organization_id)

    return UsageResponse(**usage)
