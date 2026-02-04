from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.dependencies import get_current_admin_user, get_current_user, get_db
from app.models.user import User
from app.schemas.billing import (
    CheckoutRequest,
    CheckoutResponse,
    InvoiceResponse,
    Plan,
    PortalResponse,
    SubscriptionResponse,
)
from app.schemas.common import MessageResponse
from app.services.billing_service import BillingService

router = APIRouter()


@router.get("/plans", response_model=List[Plan])
async def list_plans(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    billing_service = BillingService(db)
    plans = billing_service.get_plans()
    return [Plan(**p) for p in plans]


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    billing_service = BillingService(db)
    subscription = await billing_service.get_subscription(current_user.organization_id)

    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No subscription found",
        )

    return subscription


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout_session(
    request: CheckoutRequest,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    billing_service = BillingService(db)

    plan = billing_service.get_plan(request.plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid plan: {request.plan_id}",
        )

    try:
        result = await billing_service.create_checkout_session(
            organization_id=current_user.organization_id,
            plan_id=request.plan_id,
            billing_cycle=request.billing_cycle,
            success_url=request.success_url,
            cancel_url=request.cancel_url,
        )
        return CheckoutResponse(**result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create checkout session: {str(e)}",
        )


@router.post("/portal", response_model=PortalResponse)
async def create_portal_session(
    return_url: str,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    billing_service = BillingService(db)

    try:
        result = await billing_service.create_portal_session(
            organization_id=current_user.organization_id,
            return_url=return_url,
        )
        return PortalResponse(**result)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create portal session: {str(e)}",
        )


@router.get("/invoices", response_model=List[InvoiceResponse])
async def list_invoices(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    return []


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    if not settings.STRIPE_WEBHOOK_SECRET:
        return MessageResponse(message="Webhook received (no verification)")

    import stripe

    stripe.api_key = settings.STRIPE_SECRET_KEY

    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")

    billing_service = BillingService(db)

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        org_id = session["metadata"].get("organization_id")
        plan_id = session["metadata"].get("plan_id")

        if org_id and plan_id:
            import uuid

            subscription = await billing_service.get_subscription(uuid.UUID(org_id))
            if subscription:
                await billing_service.update_subscription(
                    subscription=subscription,
                    plan_id=plan_id,
                    status="active",
                    stripe_subscription_id=session.get("subscription"),
                )
            else:
                await billing_service.create_subscription(
                    organization_id=uuid.UUID(org_id),
                    plan_id=plan_id,
                    stripe_customer_id=session.get("customer"),
                    stripe_subscription_id=session.get("subscription"),
                    status="active",
                )

    elif event["type"] == "customer.subscription.updated":
        pass

    elif event["type"] == "customer.subscription.deleted":
        pass

    return MessageResponse(message="Webhook processed")
