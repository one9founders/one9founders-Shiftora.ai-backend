import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow import Workflow, WorkflowRun


class WorkflowService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, workflow_id: str | uuid.UUID) -> Optional[Workflow]:
        if isinstance(workflow_id, str):
            workflow_id = uuid.UUID(workflow_id)
        result = await self.db.execute(select(Workflow).where(Workflow.id == workflow_id))
        return result.scalar_one_or_none()

    async def get_by_organization(
        self,
        organization_id: uuid.UUID,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Workflow]:
        query = select(Workflow).where(Workflow.organization_id == organization_id)
        if is_active is not None:
            query = query.where(Workflow.is_active == is_active)
        query = query.offset(skip).limit(limit).order_by(Workflow.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def create(
        self,
        organization_id: uuid.UUID,
        name: str,
        description: Optional[str] = None,
        trigger_type: Optional[str] = None,
        trigger_config: Optional[dict] = None,
        steps: Optional[list] = None,
        created_by: Optional[uuid.UUID] = None,
    ) -> Workflow:
        workflow = Workflow(
            organization_id=organization_id,
            name=name,
            description=description,
            trigger_type=trigger_type,
            trigger_config=trigger_config,
            steps=steps or [],
            created_by=created_by,
            is_active=False,
        )
        self.db.add(workflow)
        await self.db.commit()
        await self.db.refresh(workflow)
        return workflow

    async def update(
        self,
        workflow: Workflow,
        name: Optional[str] = None,
        description: Optional[str] = None,
        trigger_type: Optional[str] = None,
        trigger_config: Optional[dict] = None,
        steps: Optional[list] = None,
    ) -> Workflow:
        if name is not None:
            workflow.name = name
        if description is not None:
            workflow.description = description
        if trigger_type is not None:
            workflow.trigger_type = trigger_type
        if trigger_config is not None:
            workflow.trigger_config = trigger_config
        if steps is not None:
            workflow.steps = steps

        await self.db.commit()
        await self.db.refresh(workflow)
        return workflow

    async def delete(self, workflow: Workflow) -> None:
        await self.db.delete(workflow)
        await self.db.commit()

    async def activate(self, workflow: Workflow) -> Workflow:
        workflow.is_active = True
        await self.db.commit()
        await self.db.refresh(workflow)
        return workflow

    async def deactivate(self, workflow: Workflow) -> Workflow:
        workflow.is_active = False
        await self.db.commit()
        await self.db.refresh(workflow)
        return workflow

    async def get_runs(
        self,
        workflow_id: uuid.UUID,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[WorkflowRun]:
        query = select(WorkflowRun).where(WorkflowRun.workflow_id == workflow_id)
        if status:
            query = query.where(WorkflowRun.status == status)
        query = query.offset(skip).limit(limit).order_by(WorkflowRun.started_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_run(self, run_id: str | uuid.UUID) -> Optional[WorkflowRun]:
        if isinstance(run_id, str):
            run_id = uuid.UUID(run_id)
        result = await self.db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
        return result.scalar_one_or_none()

    async def create_run(
        self,
        workflow_id: uuid.UUID,
        trigger_data: Optional[dict] = None,
    ) -> WorkflowRun:
        run = WorkflowRun(
            workflow_id=workflow_id,
            status="running",
            trigger_data=trigger_data,
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(run)
        await self.db.commit()
        await self.db.refresh(run)
        return run

    async def update_run(
        self,
        run: WorkflowRun,
        status: Optional[str] = None,
        current_step: Optional[int] = None,
        step_results: Optional[dict] = None,
        error_details: Optional[dict] = None,
    ) -> WorkflowRun:
        if status is not None:
            run.status = status
            if status in ["completed", "failed", "cancelled"]:
                run.completed_at = datetime.now(timezone.utc)
        if current_step is not None:
            run.current_step = current_step
        if step_results is not None:
            run.step_results = step_results
        if error_details is not None:
            run.error_details = error_details

        await self.db.commit()
        await self.db.refresh(run)
        return run
