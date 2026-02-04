from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class OrganizationBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)


class OrganizationCreate(OrganizationBase):
    slug: Optional[str] = None


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    logo_url: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None
    description: Optional[str] = None


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    logo_url: Optional[str]
    settings: Dict[str, Any]
    subscription_tier: str
    subscription_status: str
    trial_ends_at: Optional[datetime]
    is_active: bool
    description: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UsageResponse(BaseModel):
    total_agents: int
    active_agents: int
    total_runs: int
    total_tasks: int
    tokens_used: int
    api_calls: int
    period_start: datetime
    period_end: datetime


class UsageSummary(BaseModel):
    date: str
    tasks_count: int
    tokens_used: int
    api_calls: int
    agent_type_id: Optional[str]
