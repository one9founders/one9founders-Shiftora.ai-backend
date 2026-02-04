from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel


class IntegrationBase(BaseModel):
    provider: str
    name: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None


class IntegrationCreate(IntegrationBase):
    pass


class IntegrationUpdate(BaseModel):
    name: Optional[str] = None
    settings: Optional[Dict[str, Any]] = None


class IntegrationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    provider: str
    name: Optional[str]
    status: str
    settings: Optional[Dict[str, Any]]
    last_sync_at: Optional[datetime]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IntegrationListResponse(BaseModel):
    id: UUID
    provider: str
    name: Optional[str]
    status: str
    last_sync_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class AvailableIntegration(BaseModel):
    provider: str
    name: str
    description: str
    category: str
    oauth_scopes: list[str]
    is_available: bool = True


class IntegrationTestResponse(BaseModel):
    connected: bool
    details: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class OAuthConnectResponse(BaseModel):
    authorization_url: str
    state: str
