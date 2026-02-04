from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models.agent import AgentInstance, AgentRun


class BaseAgent(ABC):
    agent_type_id: str = None
    required_integrations: List[str] = []

    def __init__(
        self,
        instance: AgentInstance,
        llm=None,
        memory=None,
        notifications=None,
        db=None,
    ):
        self.instance = instance
        self.llm = llm
        self.memory = memory
        self.notifications = notifications
        self.db = db
        self.config = instance.config or {}
        self.run: Optional[AgentRun] = None
        self._cancelled = False
        self._logs: List[Dict] = []

    @abstractmethod
    async def execute(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    def validate_config(self) -> bool:
        pass

    async def run_agent(self) -> AgentRun:
        self.run = await self._create_run()

        try:
            await self._log("info", f"Starting agent: {self.instance.name}")

            if not self.validate_config():
                raise ValueError("Invalid agent configuration")

            await self._verify_integrations()

            result = await self.execute()

            await self._complete_run(status="completed", output=result)
            await self._log("info", "Agent completed successfully")

        except Exception as e:
            if self._cancelled:
                await self._complete_run(status="cancelled")
                await self._log("warning", "Agent run cancelled")
            else:
                await self._complete_run(
                    status="failed",
                    error={"message": str(e), "type": type(e).__name__},
                )
                await self._log("error", f"Agent failed: {str(e)}")
                if self.notifications:
                    await self.notifications.send_agent_error(self.instance, str(e))
            raise

        return self.run

    async def _create_run(self) -> AgentRun:
        if self.db:
            from app.services.agent_service import AgentService

            service = AgentService(self.db)
            return await service.create_run(instance_id=self.instance.id)

        return AgentRun(
            agent_instance_id=self.instance.id,
            status="running",
            started_at=datetime.now(timezone.utc),
        )

    async def _complete_run(
        self,
        status: str,
        output: Dict = None,
        error: Dict = None,
    ):
        if self.run:
            self.run.status = status
            self.run.completed_at = datetime.now(timezone.utc)
            self.run.output_data = output
            self.run.error_details = error

            if self.run.started_at:
                duration = (self.run.completed_at - self.run.started_at).total_seconds() * 1000
                self.run.duration_ms = int(duration)

            if self.db:
                await self.db.commit()
                await self.db.refresh(self.run)

    async def _log(self, level: str, message: str, metadata: Dict = None):
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "message": message,
            "metadata": metadata,
        }
        self._logs.append(log_entry)

        if self.db and self.run:
            from app.services.agent_service import AgentService

            service = AgentService(self.db)
            await service.add_run_log(
                run_id=self.run.id,
                level=level,
                message=message,
                metadata=metadata,
            )

    async def _verify_integrations(self):
        if not self.required_integrations:
            return

        if self.db:
            from app.services.integration_service import IntegrationService

            service = IntegrationService(self.db)
            for provider in self.required_integrations:
                integration = await service.get_by_provider(
                    organization_id=self.instance.organization_id,
                    provider=provider,
                )
                if not integration or integration.status != "connected":
                    raise ValueError(f"Required integration not connected: {provider}")

    def cancel(self):
        self._cancelled = True

    @property
    def is_cancelled(self) -> bool:
        return self._cancelled

    async def _get_integration_client(self, provider: str):
        if not self.db:
            return None

        from app.services.integration_service import IntegrationService

        service = IntegrationService(self.db)
        integration = await service.get_by_provider(
            organization_id=self.instance.organization_id,
            provider=provider,
        )

        if not integration:
            raise ValueError(f"Integration not found: {provider}")

        credentials = service.get_decrypted_credentials(integration)
        return credentials

    def get_config_value(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)
