from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AgentTypeResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    category: Optional[str]
    required_integrations: Optional[List[str]]
    config_schema: Optional[Dict[str, Any]]
    is_active: bool
    icon: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentInstanceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    config: Dict[str, Any] = Field(default_factory=dict)
    schedule_type: str = Field(default="continuous", pattern="^(continuous|hourly|daily|cron)$")
    cron_expression: Optional[str] = None


class AgentInstanceCreate(AgentInstanceBase):
    agent_type_id: str


class AgentInstanceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    schedule_type: Optional[str] = Field(None, pattern="^(continuous|hourly|daily|cron)$")
    cron_expression: Optional[str] = None


class AgentInstanceResponse(BaseModel):
    id: UUID
    organization_id: UUID
    agent_type_id: str
    name: str
    description: Optional[str]
    config: Dict[str, Any]
    status: str
    schedule_type: str
    cron_expression: Optional[str]
    last_run_at: Optional[datetime]
    next_run_at: Optional[datetime]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AgentInstanceListResponse(BaseModel):
    id: UUID
    agent_type_id: str
    name: str
    status: str
    schedule_type: str
    last_run_at: Optional[datetime]
    next_run_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentRunResponse(BaseModel):
    id: UUID
    agent_instance_id: UUID
    status: str
    started_at: datetime
    completed_at: Optional[datetime]
    tasks_total: int
    tasks_completed: int
    tasks_failed: int
    input_data: Optional[Dict[str, Any]]
    output_data: Optional[Dict[str, Any]]
    error_details: Optional[Dict[str, Any]]
    duration_ms: Optional[int]
    tokens_used: int
    cost_cents: int
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentRunLogResponse(BaseModel):
    id: UUID
    agent_run_id: UUID
    timestamp: datetime
    level: str
    message: str
    metadata: Optional[Dict[str, Any]]

    model_config = {"from_attributes": True}


class AgentTriggerRequest(BaseModel):
    input_data: Optional[Dict[str, Any]] = None
