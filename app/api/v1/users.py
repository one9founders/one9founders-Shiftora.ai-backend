from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_admin_user, get_current_user, get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.user import UserInvite, UserListResponse, UserResponse, UserRoleUpdate, UserUpdate
from app.services.notification_service import NotificationService
from app.services.user_service import UserService

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_current_user_profile(
    request: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user_service = UserService(db)
    updated_user = await user_service.update(
        user=current_user,
        full_name=request.full_name,
        avatar_url=request.avatar_url,
    )
    return updated_user


@router.get("", response_model=List[UserListResponse])
async def list_organization_users(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    user_service = UserService(db)
    users = await user_service.get_by_organization(
        organization_id=current_user.organization_id,
        skip=skip,
        limit=limit,
    )
    return users


@router.post("/invite", response_model=MessageResponse)
async def invite_user(
    request: UserInvite,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    user_service = UserService(db)
    existing_user = await user_service.get_by_email(request.email)

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists",
        )

    from app.core.security import create_access_token
    from app.services.org_service import OrganizationService

    org_service = OrganizationService(db)
    org = await org_service.get_by_id(current_user.organization_id)

    invite_token = create_access_token(
        data={
            "email": request.email,
            "org_id": str(current_user.organization_id),
            "role": request.role,
            "type": "invite",
        }
    )

    notification_service = NotificationService()
    await notification_service.send_invite_email(
        email=request.email,
        inviter_name=current_user.full_name or current_user.email,
        org_name=org.name if org else "Organization",
        invite_token=invite_token,
    )

    return MessageResponse(message=f"Invitation sent to {request.email}")


@router.patch("/{user_id}/role", response_model=UserResponse)
async def update_user_role(
    user_id: UUID,
    request: UserRoleUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    user_service = UserService(db)
    user = await user_service.get_by_id(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify users from other organizations",
        )

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot change your own role",
        )

    updated_user = await user_service.update(user=user, role=request.role)
    return updated_user


@router.delete("/{user_id}", response_model=MessageResponse)
async def remove_user_from_organization(
    user_id: UUID,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    user_service = UserService(db)
    user = await user_service.get_by_id(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot remove users from other organizations",
        )

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove yourself from the organization",
        )

    await user_service.delete(user)
    return MessageResponse(message="User removed from organization")
