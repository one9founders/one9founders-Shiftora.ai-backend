import asyncio
from uuid import UUID

from app.workers.celery_app import celery_app


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=3)
def execute_agent(self, agent_instance_id: str, input_data: dict = None):
    async def _execute():
        from app.agents import get_agent_class
        from app.core.database import async_session_maker
        from app.llm import LLMProvider, get_llm
        from app.services.agent_service import AgentService
        from app.services.notification_service import NotificationService

        async with async_session_maker() as db:
            agent_service = AgentService(db)
            instance = await agent_service.get_instance(UUID(agent_instance_id))

            if not instance:
                raise ValueError(f"Agent instance not found: {agent_instance_id}")

            agent_class = get_agent_class(instance.agent_type_id)

            llm = None
            try:
                llm = get_llm(LLMProvider.OPENAI)
            except Exception:
                pass

            notifications = NotificationService()

            agent = agent_class(
                instance=instance,
                llm=llm,
                notifications=notifications,
                db=db,
            )

            run = await agent.run_agent()

            return {
                "run_id": str(run.id),
                "status": run.status,
                "tasks_completed": run.tasks_completed,
                "tasks_failed": run.tasks_failed,
            }

    try:
        return run_async(_execute())
    except Exception as exc:
        self.retry(exc=exc, countdown=60 * (self.request.retries + 1))


@celery_app.task
def run_scheduled_agents():
    async def _run_scheduled():
        from app.core.database import async_session_maker
        from app.services.agent_service import AgentService

        async with async_session_maker() as db:
            agent_service = AgentService(db)
            due_agents = await agent_service.get_due_agents()

            for agent in due_agents:
                execute_agent.delay(str(agent.id))

            return {"agents_triggered": len(due_agents)}

    return run_async(_run_scheduled())


@celery_app.task
def stop_agent_run(run_id: str):
    async def _stop():
        from app.core.database import async_session_maker
        from app.services.agent_service import AgentService

        async with async_session_maker() as db:
            agent_service = AgentService(db)
            run = await agent_service.get_run(UUID(run_id))

            if run and run.status == "running":
                await agent_service.complete_run(run, status="cancelled")
                return {"status": "cancelled"}

            return {"status": run.status if run else "not_found"}

    return run_async(_stop())
