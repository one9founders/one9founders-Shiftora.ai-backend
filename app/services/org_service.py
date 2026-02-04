import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent import AgentInstance, AgentRun
from app.models.organization import Organization
from app.models.subscription import UsageRecord


class OrganizationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, org_id: str | uuid.UUID) -> Optional[Organization]:
        if isinstance(org_id, str):
            org_id = uuid.UUID(org_id)
        result = await self.db.execute(select(Organization).where(Organization.id == org_id))
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Organization]:
        result = await self.db.execute(select(Organization).where(Organization.slug == slug))
        return result.scalar_one_or_none()

    async def create(
        self,
        name: str,
        slug: Optional[str] = None,
        subscription_tier: str = "starter",
        trial_days: int = 14,
    ) -> Organization:
        if not slug:
            slug = self._generate_slug(name)

        existing = await self.get_by_slug(slug)
        if existing:
            slug = f"{slug}-{uuid.uuid4().hex[:6]}"

        org = Organization(
            name=name,
            slug=slug,
            subscription_tier=subscription_tier,
            subscription_status="trial",
            trial_ends_at=datetime.now(timezone.utc) + timedelta(days=trial_days),
        )
        self.db.add(org)
        await self.db.commit()
        await self.db.refresh(org)
        return org

    async def update(
        self,
        org: Organization,
        name: Optional[str] = None,
        logo_url: Optional[str] = None,
        settings: Optional[dict] = None,
        description: Optional[str] = None,
    ) -> Organization:
        if name is not None:
            org.name = name
        if logo_url is not None:
            org.logo_url = logo_url
        if settings is not None:
            org.settings = settings
        if description is not None:
            org.description = description

        await self.db.commit()
        await self.db.refresh(org)
        return org

    async def delete(self, org: Organization) -> None:
        await self.db.delete(org)
        await self.db.commit()

    async def get_usage(self, org_id: uuid.UUID) -> dict:
        total_agents = await self.db.execute(
            select(func.count(AgentInstance.id)).where(AgentInstance.organization_id == org_id)
        )
        total_agents_count = total_agents.scalar() or 0

        active_agents = await self.db.execute(
            select(func.count(AgentInstance.id)).where(
                AgentInstance.organization_id == org_id, AgentInstance.status == "active"
            )
        )
        active_agents_count = active_agents.scalar() or 0

        now = datetime.now(timezone.utc)
        period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        total_runs = await self.db.execute(
            select(func.count(AgentRun.id))
            .join(AgentInstance)
            .where(
                AgentInstance.organization_id == org_id,
                AgentRun.started_at >= period_start,
            )
        )
        total_runs_count = total_runs.scalar() or 0

        usage_stats = await self.db.execute(
            select(
                func.sum(UsageRecord.tasks_count),
                func.sum(UsageRecord.tokens_used),
                func.sum(UsageRecord.api_calls),
            ).where(
                UsageRecord.organization_id == org_id,
                UsageRecord.date >= period_start.date(),
            )
        )
        usage_row = usage_stats.one()

        return {
            "total_agents": total_agents_count,
            "active_agents": active_agents_count,
            "total_runs": total_runs_count,
            "total_tasks": usage_row[0] or 0,
            "tokens_used": usage_row[1] or 0,
            "api_calls": usage_row[2] or 0,
            "period_start": period_start,
            "period_end": now,
        }

    def _generate_slug(self, name: str) -> str:
        slug = name.lower()
        slug = re.sub(r"[^a-z0-9\s-]", "", slug)
        slug = re.sub(r"[\s_]+", "-", slug)
        slug = re.sub(r"-+", "-", slug)
        slug = slug.strip("-")
        return slug[:100]
