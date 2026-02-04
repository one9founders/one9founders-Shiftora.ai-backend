import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.agent import AgentInstance, AgentRun, AgentRunLog, AgentType


class AgentService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_agent_types(self, active_only: bool = True) -> List[AgentType]:
        query = select(AgentType)
        if active_only:
            query = query.where(AgentType.is_active.is_(True))
        result = await self.db.execute(query.order_by(AgentType.name))
        return list(result.scalars().all())

    async def get_agent_type(self, type_id: str) -> Optional[AgentType]:
        result = await self.db.execute(select(AgentType).where(AgentType.id == type_id))
        return result.scalar_one_or_none()

    async def get_instance(self, instance_id: str | uuid.UUID) -> Optional[AgentInstance]:
        if isinstance(instance_id, str):
            instance_id = uuid.UUID(instance_id)
        result = await self.db.execute(
            select(AgentInstance)
            .where(AgentInstance.id == instance_id)
            .options(selectinload(AgentInstance.agent_type))
        )
        return result.scalar_one_or_none()

    async def get_instances_by_organization(
        self,
        organization_id: uuid.UUID,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AgentInstance]:
        query = select(AgentInstance).where(AgentInstance.organization_id == organization_id)
        if status:
            query = query.where(AgentInstance.status == status)
        query = query.offset(skip).limit(limit).order_by(AgentInstance.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def create_instance(
        self,
        organization_id: uuid.UUID,
        agent_type_id: str,
        name: str,
        description: Optional[str] = None,
        config: Optional[dict] = None,
        schedule_type: str = "continuous",
        cron_expression: Optional[str] = None,
    ) -> AgentInstance:
        instance = AgentInstance(
            organization_id=organization_id,
            agent_type_id=agent_type_id,
            name=name,
            description=description,
            config=config or {},
            schedule_type=schedule_type,
            cron_expression=cron_expression,
            status="paused",
        )
        self.db.add(instance)
        await self.db.commit()
        await self.db.refresh(instance)
        return instance

    async def update_instance(
        self,
        instance: AgentInstance,
        name: Optional[str] = None,
        description: Optional[str] = None,
        config: Optional[dict] = None,
        schedule_type: Optional[str] = None,
        cron_expression: Optional[str] = None,
    ) -> AgentInstance:
        if name is not None:
            instance.name = name
        if description is not None:
            instance.description = description
        if config is not None:
            instance.config = config
        if schedule_type is not None:
            instance.schedule_type = schedule_type
        if cron_expression is not None:
            instance.cron_expression = cron_expression

        await self.db.commit()
        await self.db.refresh(instance)
        return instance

    async def delete_instance(self, instance: AgentInstance) -> None:
        await self.db.delete(instance)
        await self.db.commit()

    async def start_instance(self, instance: AgentInstance) -> AgentInstance:
        instance.status = "active"
        instance.error_message = None
        await self.db.commit()
        await self.db.refresh(instance)
        return instance

    async def stop_instance(self, instance: AgentInstance) -> AgentInstance:
        instance.status = "paused"
        await self.db.commit()
        await self.db.refresh(instance)
        return instance

    async def set_instance_error(
        self, instance: AgentInstance, error_message: str
    ) -> AgentInstance:
        instance.status = "error"
        instance.error_message = error_message
        await self.db.commit()
        await self.db.refresh(instance)
        return instance

    async def get_runs(
        self,
        instance_id: uuid.UUID,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[AgentRun]:
        query = select(AgentRun).where(AgentRun.agent_instance_id == instance_id)
        if status:
            query = query.where(AgentRun.status == status)
        query = query.offset(skip).limit(limit).order_by(AgentRun.started_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_run(self, run_id: str | uuid.UUID) -> Optional[AgentRun]:
        if isinstance(run_id, str):
            run_id = uuid.UUID(run_id)
        result = await self.db.execute(select(AgentRun).where(AgentRun.id == run_id))
        return result.scalar_one_or_none()

    async def create_run(
        self,
        instance_id: uuid.UUID,
        input_data: Optional[dict] = None,
    ) -> AgentRun:
        run = AgentRun(
            agent_instance_id=instance_id,
            status="running",
            started_at=datetime.now(timezone.utc),
            input_data=input_data,
        )
        self.db.add(run)
        await self.db.commit()
        await self.db.refresh(run)
        return run

    async def complete_run(
        self,
        run: AgentRun,
        status: str,
        output_data: Optional[dict] = None,
        error_details: Optional[dict] = None,
        tasks_total: int = 0,
        tasks_completed: int = 0,
        tasks_failed: int = 0,
        tokens_used: int = 0,
        cost_cents: int = 0,
    ) -> AgentRun:
        run.status = status
        run.completed_at = datetime.now(timezone.utc)
        run.output_data = output_data
        run.error_details = error_details
        run.tasks_total = tasks_total
        run.tasks_completed = tasks_completed
        run.tasks_failed = tasks_failed
        run.tokens_used = tokens_used
        run.cost_cents = cost_cents

        if run.started_at:
            duration = (run.completed_at - run.started_at).total_seconds() * 1000
            run.duration_ms = int(duration)

        await self.db.commit()
        await self.db.refresh(run)
        return run

    async def get_run_logs(
        self,
        run_id: uuid.UUID,
        level: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AgentRunLog]:
        query = select(AgentRunLog).where(AgentRunLog.agent_run_id == run_id)
        if level:
            query = query.where(AgentRunLog.level == level)
        query = query.offset(skip).limit(limit).order_by(AgentRunLog.timestamp.asc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def add_run_log(
        self,
        run_id: uuid.UUID,
        level: str,
        message: str,
        metadata: Optional[dict] = None,
    ) -> AgentRunLog:
        log = AgentRunLog(
            agent_run_id=run_id,
            level=level,
            message=message,
            metadata=metadata,
            timestamp=datetime.now(timezone.utc),
        )
        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)
        return log

    async def get_due_agents(self) -> List[AgentInstance]:
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(AgentInstance).where(
                AgentInstance.status == "active",
                AgentInstance.next_run_at <= now,
            )
        )
        return list(result.scalars().all())
