from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.agent import (
    AgentInstanceCreate,
    AgentInstanceListResponse,
    AgentInstanceResponse,
    AgentInstanceUpdate,
    AgentRunLogResponse,
    AgentRunResponse,
    AgentTriggerRequest,
    AgentTypeResponse,
)
from app.schemas.common import MessageResponse
from app.services.agent_service import AgentService

router = APIRouter()


@router.get("/types", response_model=List[AgentTypeResponse])
async def list_agent_types(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent_types = await agent_service.get_agent_types()
    return agent_types


@router.get("", response_model=List[AgentInstanceListResponse])
async def list_agents(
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

    agent_service = AgentService(db)
    agents = await agent_service.get_instances_by_organization(
        organization_id=current_user.organization_id,
        status=status,
        skip=skip,
        limit=limit,
    )
    return agents


@router.post("", response_model=AgentInstanceResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(
    request: AgentInstanceCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    agent_service = AgentService(db)

    agent_type = await agent_service.get_agent_type(request.agent_type_id)
    if not agent_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid agent type: {request.agent_type_id}",
        )

    agent = await agent_service.create_instance(
        organization_id=current_user.organization_id,
        agent_type_id=request.agent_type_id,
        name=request.name,
        description=request.description,
        config=request.config,
        schedule_type=request.schedule_type,
        cron_expression=request.cron_expression,
    )

    return agent


@router.get("/{agent_id}", response_model=AgentInstanceResponse)
async def get_agent(
    agent_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    return agent


@router.patch("/{agent_id}", response_model=AgentInstanceResponse)
async def update_agent(
    agent_id: UUID,
    request: AgentInstanceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    updated_agent = await agent_service.update_instance(
        instance=agent,
        name=request.name,
        description=request.description,
        config=request.config,
        schedule_type=request.schedule_type,
        cron_expression=request.cron_expression,
    )

    return updated_agent


@router.delete("/{agent_id}", response_model=MessageResponse)
async def delete_agent(
    agent_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    await agent_service.delete_instance(agent)
    return MessageResponse(message="Agent deleted successfully")


@router.post("/{agent_id}/start", response_model=AgentInstanceResponse)
async def start_agent(
    agent_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    started_agent = await agent_service.start_instance(agent)
    return started_agent


@router.post("/{agent_id}/stop", response_model=AgentInstanceResponse)
async def stop_agent(
    agent_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    stopped_agent = await agent_service.stop_instance(agent)
    return stopped_agent


@router.post("/{agent_id}/trigger", response_model=AgentRunResponse)
async def trigger_agent(
    agent_id: UUID,
    request: AgentTriggerRequest = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    input_data = request.input_data if request else None
    run = await agent_service.create_run(
        instance_id=agent.id,
        input_data=input_data,
    )

    return run


@router.get("/{agent_id}/runs", response_model=List[AgentRunResponse])
async def list_agent_runs(
    agent_id: UUID,
    status: Optional[str] = Query(None, description="Filter by status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    runs = await agent_service.get_runs(
        instance_id=agent_id,
        status=status,
        skip=skip,
        limit=limit,
    )

    return runs


@router.get("/{agent_id}/runs/{run_id}", response_model=AgentRunResponse)
async def get_agent_run(
    agent_id: UUID,
    run_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    run = await agent_service.get_run(run_id)

    if not run or run.agent_instance_id != agent_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    return run


@router.get("/{agent_id}/runs/{run_id}/logs", response_model=List[AgentRunLogResponse])
async def get_agent_run_logs(
    agent_id: UUID,
    run_id: UUID,
    level: Optional[str] = Query(None, description="Filter by log level"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    agent_service = AgentService(db)
    agent = await agent_service.get_instance(agent_id)

    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    if agent.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    run = await agent_service.get_run(run_id)

    if not run or run.agent_instance_id != agent_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    logs = await agent_service.get_run_logs(
        run_id=run_id,
        level=level,
        skip=skip,
        limit=limit,
    )

    return logs
