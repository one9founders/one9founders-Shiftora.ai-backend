from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel


class PlanFeature(BaseModel):
    name: str
    included: bool
    limit: Optional[int] = None


class Plan(BaseModel):
    id: str
    name: str
    description: str
    price_monthly: int
    price_yearly: int
    features: List[PlanFeature]
    max_agents: int
    max_users: int
    max_integrations: int


class SubscriptionResponse(BaseModel):
    id: UUID
    organization_id: UUID
    plan_id: str
    status: str
    stripe_customer_id: Optional[str]
    stripe_subscription_id: Optional[str]
    current_period_start: Optional[datetime]
    current_period_end: Optional[datetime]
    cancel_at_period_end: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CheckoutRequest(BaseModel):
    plan_id: str
    billing_cycle: str = "monthly"
    success_url: str
    cancel_url: str


class CheckoutResponse(BaseModel):
    checkout_url: str
    session_id: str


class PortalResponse(BaseModel):
    portal_url: str


class InvoiceResponse(BaseModel):
    id: str
    amount: int
    currency: str
    status: str
    invoice_url: Optional[str]
    created_at: datetime
    paid_at: Optional[datetime]


class WebhookEvent(BaseModel):
    type: str
    data: Dict[str, Any]
