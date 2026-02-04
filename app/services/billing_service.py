import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.subscription import Subscription

PLANS = [
    {
        "id": "starter",
        "name": "Starter",
        "description": "Perfect for small teams getting started with AI automation",
        "price_monthly": 4900,
        "price_yearly": 49000,
        "max_agents": 3,
        "max_users": 5,
        "max_integrations": 3,
        "features": [
            {"name": "AI Agents", "included": True, "limit": 3},
            {"name": "Team Members", "included": True, "limit": 5},
            {"name": "Integrations", "included": True, "limit": 3},
            {"name": "Agent Runs/month", "included": True, "limit": 1000},
            {"name": "Email Support", "included": True, "limit": None},
            {"name": "Analytics Dashboard", "included": True, "limit": None},
            {"name": "Custom Workflows", "included": False, "limit": None},
            {"name": "API Access", "included": False, "limit": None},
        ],
    },
    {
        "id": "professional",
        "name": "Professional",
        "description": "For growing teams that need more power and flexibility",
        "price_monthly": 14900,
        "price_yearly": 149000,
        "max_agents": 10,
        "max_users": 20,
        "max_integrations": 10,
        "features": [
            {"name": "AI Agents", "included": True, "limit": 10},
            {"name": "Team Members", "included": True, "limit": 20},
            {"name": "Integrations", "included": True, "limit": 10},
            {"name": "Agent Runs/month", "included": True, "limit": 10000},
            {"name": "Priority Support", "included": True, "limit": None},
            {"name": "Analytics Dashboard", "included": True, "limit": None},
            {"name": "Custom Workflows", "included": True, "limit": 10},
            {"name": "API Access", "included": True, "limit": None},
        ],
    },
    {
        "id": "enterprise",
        "name": "Enterprise",
        "description": "For large organizations with advanced needs",
        "price_monthly": 49900,
        "price_yearly": 499000,
        "max_agents": -1,
        "max_users": -1,
        "max_integrations": -1,
        "features": [
            {"name": "AI Agents", "included": True, "limit": None},
            {"name": "Team Members", "included": True, "limit": None},
            {"name": "Integrations", "included": True, "limit": None},
            {"name": "Agent Runs/month", "included": True, "limit": None},
            {"name": "Dedicated Support", "included": True, "limit": None},
            {"name": "Analytics Dashboard", "included": True, "limit": None},
            {"name": "Custom Workflows", "included": True, "limit": None},
            {"name": "API Access", "included": True, "limit": None},
            {"name": "SSO/SAML", "included": True, "limit": None},
            {"name": "Custom Integrations", "included": True, "limit": None},
        ],
    },
]


class BillingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def get_plans(self) -> List[dict]:
        return PLANS

    def get_plan(self, plan_id: str) -> Optional[dict]:
        for plan in PLANS:
            if plan["id"] == plan_id:
                return plan
        return None

    async def get_subscription(self, organization_id: uuid.UUID) -> Optional[Subscription]:
        result = await self.db.execute(
            select(Subscription)
            .where(Subscription.organization_id == organization_id)
            .order_by(Subscription.created_at.desc())
        )
        return result.scalar_one_or_none()

    async def create_subscription(
        self,
        organization_id: uuid.UUID,
        plan_id: str,
        stripe_customer_id: Optional[str] = None,
        stripe_subscription_id: Optional[str] = None,
        status: str = "trialing",
    ) -> Subscription:
        subscription = Subscription(
            organization_id=organization_id,
            plan_id=plan_id,
            stripe_customer_id=stripe_customer_id,
            stripe_subscription_id=stripe_subscription_id,
            status=status,
            current_period_start=datetime.now(timezone.utc),
        )
        self.db.add(subscription)
        await self.db.commit()
        await self.db.refresh(subscription)
        return subscription

    async def update_subscription(
        self,
        subscription: Subscription,
        plan_id: Optional[str] = None,
        status: Optional[str] = None,
        stripe_subscription_id: Optional[str] = None,
        current_period_start: Optional[datetime] = None,
        current_period_end: Optional[datetime] = None,
        cancel_at_period_end: Optional[bool] = None,
    ) -> Subscription:
        if plan_id is not None:
            subscription.plan_id = plan_id
        if status is not None:
            subscription.status = status
        if stripe_subscription_id is not None:
            subscription.stripe_subscription_id = stripe_subscription_id
        if current_period_start is not None:
            subscription.current_period_start = current_period_start
        if current_period_end is not None:
            subscription.current_period_end = current_period_end
        if cancel_at_period_end is not None:
            subscription.cancel_at_period_end = cancel_at_period_end

        await self.db.commit()
        await self.db.refresh(subscription)
        return subscription

    async def create_checkout_session(
        self,
        organization_id: uuid.UUID,
        plan_id: str,
        billing_cycle: str,
        success_url: str,
        cancel_url: str,
    ) -> dict:
        if not settings.STRIPE_SECRET_KEY:
            return {
                "checkout_url": f"{success_url}?session_id=mock_session",
                "session_id": "mock_session",
            }

        import stripe

        stripe.api_key = settings.STRIPE_SECRET_KEY

        plan = self.get_plan(plan_id)
        if not plan:
            raise ValueError(f"Invalid plan: {plan_id}")

        price = plan["price_monthly"] if billing_cycle == "monthly" else plan["price_yearly"]

        session = stripe.checkout.Session.create(
            mode="subscription",
            success_url=success_url,
            cancel_url=cancel_url,
            line_items=[
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {
                            "name": f"Shiftora {plan['name']} Plan",
                            "description": plan["description"],
                        },
                        "unit_amount": price,
                        "recurring": {
                            "interval": "month" if billing_cycle == "monthly" else "year"
                        },
                    },
                    "quantity": 1,
                }
            ],
            metadata={"organization_id": str(organization_id), "plan_id": plan_id},
        )

        return {"checkout_url": session.url, "session_id": session.id}

    async def create_portal_session(self, organization_id: uuid.UUID, return_url: str) -> dict:
        subscription = await self.get_subscription(organization_id)
        if not subscription or not subscription.stripe_customer_id:
            raise ValueError("No active subscription found")

        if not settings.STRIPE_SECRET_KEY:
            return {"portal_url": return_url}

        import stripe

        stripe.api_key = settings.STRIPE_SECRET_KEY

        session = stripe.billing_portal.Session.create(
            customer=subscription.stripe_customer_id,
            return_url=return_url,
        )

        return {"portal_url": session.url}
