import uuid
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import BaseModel, TimestampMixin

if TYPE_CHECKING:
    from app.models.organization import Organization


class AgentType(Base, TimestampMixin):
    __tablename__ = "agent_types"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    required_integrations: Mapped[Optional[List[str]]] = mapped_column(ARRAY(Text), nullable=True)
    config_schema: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    icon: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    instances: Mapped[List["AgentInstance"]] = relationship(
        "AgentInstance", back_populates="agent_type"
    )

    def __repr__(self) -> str:
        return f"<AgentType {self.id}>"


class AgentInstance(BaseModel):
    __tablename__ = "agent_instances"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    agent_type_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("agent_types.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    config: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    status: Mapped[str] = mapped_column(String(50), default="paused", server_default="paused")
    schedule_type: Mapped[str] = mapped_column(
        String(50), default="continuous", server_default="continuous"
    )
    cron_expression: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    organization: Mapped["Organization"] = relationship(
        "Organization", back_populates="agent_instances"
    )
    agent_type: Mapped["AgentType"] = relationship("AgentType", back_populates="instances")
    runs: Mapped[List["AgentRun"]] = relationship(
        "AgentRun", back_populates="agent_instance", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<AgentInstance {self.name}>"


class AgentRun(BaseModel):
    __tablename__ = "agent_runs"

    agent_instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_instances.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    tasks_total: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    tasks_completed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    tasks_failed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    input_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    output_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    error_details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    cost_cents: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    agent_instance: Mapped["AgentInstance"] = relationship("AgentInstance", back_populates="runs")
    logs: Mapped[List["AgentRunLog"]] = relationship(
        "AgentRunLog", back_populates="agent_run", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<AgentRun {self.id} - {self.status}>"


class AgentRunLog(BaseModel):
    __tablename__ = "agent_run_logs"

    agent_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    log_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    agent_run: Mapped["AgentRun"] = relationship("AgentRun", back_populates="logs")

    def __repr__(self) -> str:
        return f"<AgentRunLog {self.level}: {self.message[:50]}>"
