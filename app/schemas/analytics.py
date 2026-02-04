from datetime import datetime

from pydantic import BaseModel


class DashboardMetrics(BaseModel):
    total_agents: int
    active_agents: int
    total_runs_today: int
    total_runs_week: int
    tasks_completed_today: int
    tasks_completed_week: int
    success_rate: float
    tokens_used_today: int
    tokens_used_week: int


class AgentPerformance(BaseModel):
    agent_id: str
    agent_name: str
    agent_type: str
    total_runs: int
    successful_runs: int
    failed_runs: int
    success_rate: float
    avg_duration_ms: int
    total_tasks: int
    tokens_used: int


class UsageOverTime(BaseModel):
    date: str
    tasks_count: int
    tokens_used: int
    api_calls: int
    runs_count: int


class AnalyticsDateRange(BaseModel):
    start_date: datetime
    end_date: datetime


class ExportRequest(BaseModel):
    start_date: datetime
    end_date: datetime
    include_agents: bool = True
    include_runs: bool = True
    include_usage: bool = True
    format: str = "csv"
