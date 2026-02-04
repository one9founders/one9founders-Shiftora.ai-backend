from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_db
from app.models.agent import AgentInstance, AgentRun
from app.models.subscription import UsageRecord
from app.models.user import User
from app.schemas.analytics import AgentPerformance, DashboardMetrics, ExportRequest, UsageOverTime

router = APIRouter()


@router.get("/dashboard", response_model=DashboardMetrics)
async def get_dashboard_metrics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    org_id = current_user.organization_id
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=7)

    total_agents = await db.execute(
        select(func.count(AgentInstance.id)).where(AgentInstance.organization_id == org_id)
    )
    total_agents_count = total_agents.scalar() or 0

    active_agents = await db.execute(
        select(func.count(AgentInstance.id)).where(
            AgentInstance.organization_id == org_id, AgentInstance.status == "active"
        )
    )
    active_agents_count = active_agents.scalar() or 0

    runs_today = await db.execute(
        select(func.count(AgentRun.id))
        .join(AgentInstance)
        .where(
            AgentInstance.organization_id == org_id,
            AgentRun.started_at >= today_start,
        )
    )
    runs_today_count = runs_today.scalar() or 0

    runs_week = await db.execute(
        select(func.count(AgentRun.id))
        .join(AgentInstance)
        .where(
            AgentInstance.organization_id == org_id,
            AgentRun.started_at >= week_start,
        )
    )
    runs_week_count = runs_week.scalar() or 0

    tasks_today = await db.execute(
        select(func.sum(AgentRun.tasks_completed))
        .join(AgentInstance)
        .where(
            AgentInstance.organization_id == org_id,
            AgentRun.started_at >= today_start,
        )
    )
    tasks_today_count = tasks_today.scalar() or 0

    tasks_week = await db.execute(
        select(func.sum(AgentRun.tasks_completed))
        .join(AgentInstance)
        .where(
            AgentInstance.organization_id == org_id,
            AgentRun.started_at >= week_start,
        )
    )
    tasks_week_count = tasks_week.scalar() or 0

    successful_runs = await db.execute(
        select(func.count(AgentRun.id))
        .join(AgentInstance)
        .where(
            AgentInstance.organization_id == org_id,
            AgentRun.started_at >= week_start,
            AgentRun.status == "completed",
        )
    )
    successful_count = successful_runs.scalar() or 0
    success_rate = (successful_count / runs_week_count * 100) if runs_week_count > 0 else 0

    tokens_today = await db.execute(
        select(func.sum(AgentRun.tokens_used))
        .join(AgentInstance)
        .where(
            AgentInstance.organization_id == org_id,
            AgentRun.started_at >= today_start,
        )
    )
    tokens_today_count = tokens_today.scalar() or 0

    tokens_week = await db.execute(
        select(func.sum(AgentRun.tokens_used))
        .join(AgentInstance)
        .where(
            AgentInstance.organization_id == org_id,
            AgentRun.started_at >= week_start,
        )
    )
    tokens_week_count = tokens_week.scalar() or 0

    return DashboardMetrics(
        total_agents=total_agents_count,
        active_agents=active_agents_count,
        total_runs_today=runs_today_count,
        total_runs_week=runs_week_count,
        tasks_completed_today=tasks_today_count,
        tasks_completed_week=tasks_week_count,
        success_rate=round(success_rate, 2),
        tokens_used_today=tokens_today_count,
        tokens_used_week=tokens_week_count,
    )


@router.get("/agents", response_model=List[AgentPerformance])
async def get_agent_performance(
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    org_id = current_user.organization_id
    start_date = datetime.now(timezone.utc) - timedelta(days=days)

    agents_result = await db.execute(
        select(AgentInstance).where(AgentInstance.organization_id == org_id)
    )
    agents = agents_result.scalars().all()

    performance_data = []
    for agent in agents:
        runs_result = await db.execute(
            select(AgentRun).where(
                AgentRun.agent_instance_id == agent.id,
                AgentRun.started_at >= start_date,
            )
        )
        runs = runs_result.scalars().all()

        total_runs = len(runs)
        successful_runs = sum(1 for r in runs if r.status == "completed")
        failed_runs = sum(1 for r in runs if r.status == "failed")
        success_rate = (successful_runs / total_runs * 100) if total_runs > 0 else 0

        durations = [r.duration_ms for r in runs if r.duration_ms]
        avg_duration = int(sum(durations) / len(durations)) if durations else 0

        total_tasks = sum(r.tasks_completed for r in runs)
        tokens_used = sum(r.tokens_used for r in runs)

        performance_data.append(
            AgentPerformance(
                agent_id=str(agent.id),
                agent_name=agent.name,
                agent_type=agent.agent_type_id,
                total_runs=total_runs,
                successful_runs=successful_runs,
                failed_runs=failed_runs,
                success_rate=round(success_rate, 2),
                avg_duration_ms=avg_duration,
                total_tasks=total_tasks,
                tokens_used=tokens_used,
            )
        )

    return performance_data


@router.get("/usage", response_model=List[UsageOverTime])
async def get_usage_over_time(
    days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    org_id = current_user.organization_id
    start_date = datetime.now(timezone.utc) - timedelta(days=days)

    usage_result = await db.execute(
        select(UsageRecord)
        .where(
            UsageRecord.organization_id == org_id,
            UsageRecord.date >= start_date.date(),
        )
        .order_by(UsageRecord.date)
    )
    usage_records = usage_result.scalars().all()

    usage_by_date = {}
    for record in usage_records:
        date_str = record.date.isoformat()
        if date_str not in usage_by_date:
            usage_by_date[date_str] = {
                "tasks_count": 0,
                "tokens_used": 0,
                "api_calls": 0,
                "runs_count": 0,
            }
        usage_by_date[date_str]["tasks_count"] += record.tasks_count
        usage_by_date[date_str]["tokens_used"] += record.tokens_used
        usage_by_date[date_str]["api_calls"] += record.api_calls

    return [
        UsageOverTime(
            date=date,
            tasks_count=data["tasks_count"],
            tokens_used=data["tokens_used"],
            api_calls=data["api_calls"],
            runs_count=data["runs_count"],
        )
        for date, data in sorted(usage_by_date.items())
    ]


@router.post("/export")
async def export_analytics(
    request: ExportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not part of an organization",
        )

    import csv
    import io

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["Date", "Agent", "Runs", "Tasks", "Tokens", "Success Rate"])

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=analytics_export.csv"},
    )
