from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class WorkflowStep(BaseModel):
    id: str
    type: str
    name: str
    config: Dict[str, Any] = Field(default_factory=dict)
    next_step: Optional[str] = None
    on_error: Optional[str] = None


class WorkflowBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    trigger_type: Optional[str] = Field(None, pattern="^(manual|schedule|webhook|event)$")
    trigger_config: Optional[Dict[str, Any]] = None
    steps: List[WorkflowStep] = Field(default_factory=list)


class WorkflowCreate(WorkflowBase):
    pass


class WorkflowUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    trigger_type: Optional[str] = Field(None, pattern="^(manual|schedule|webhook|event)$")
    trigger_config: Optional[Dict[str, Any]] = None
    steps: Optional[List[WorkflowStep]] = None


class WorkflowResponse(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    description: Optional[str]
    trigger_type: Optional[str]
    trigger_config: Optional[Dict[str, Any]]
    steps: List[Dict[str, Any]]
    is_active: bool
    created_by: Optional[UUID]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkflowListResponse(BaseModel):
    id: UUID
    name: str
    trigger_type: Optional[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class WorkflowRunResponse(BaseModel):
    id: UUID
    workflow_id: UUID
    status: str
    trigger_data: Optional[Dict[str, Any]]
    current_step: int
    step_results: Optional[Dict[str, Any]]
    started_at: datetime
    completed_at: Optional[datetime]
    error_details: Optional[Dict[str, Any]]
    created_at: datetime

    model_config = {"from_attributes": True}


class WorkflowTriggerRequest(BaseModel):
    trigger_data: Optional[Dict[str, Any]] = None
