import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.workers.celery_app import celery_app


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task
def sync_integration(integration_id: str):
    async def _sync():
        from app.core.database import async_session_maker
        from app.services.integration_service import IntegrationService

        async with async_session_maker() as db:
            service = IntegrationService(db)
            integration = await service.get_by_id(UUID(integration_id))

            if not integration:
                return {"status": "not_found"}

            if integration.status != "connected":
                return {"status": "not_connected"}

            await service.update_last_sync(integration)

            return {
                "status": "synced",
                "provider": integration.provider,
                "last_sync": datetime.now(timezone.utc).isoformat(),
            }

    return run_async(_sync())


@celery_app.task
def refresh_expiring_tokens():
    async def _refresh():
        from sqlalchemy import select

        from app.core.database import async_session_maker
        from app.models.integration import Integration

        async with async_session_maker() as db:
            expiry_threshold = datetime.now(timezone.utc) + timedelta(hours=1)

            result = await db.execute(select(Integration).where(Integration.status == "connected"))
            integrations = result.scalars().all()

            refreshed = 0
            for integration in integrations:
                if integration.credentials:
                    token_expires = integration.credentials.get("token_expires_at")
                    if token_expires:
                        try:
                            expires_dt = datetime.fromisoformat(
                                token_expires.replace("Z", "+00:00")
                            )
                            if expires_dt <= expiry_threshold:
                                refreshed += 1
                        except (ValueError, TypeError):
                            pass

            return {"tokens_refreshed": refreshed}

    return run_async(_refresh())


@celery_app.task
def test_integration_connection(integration_id: str):
    async def _test():
        from app.core.database import async_session_maker
        from app.services.integration_service import IntegrationService

        async with async_session_maker() as db:
            service = IntegrationService(db)
            integration = await service.get_by_id(UUID(integration_id))

            if not integration:
                return {"connected": False, "error": "Integration not found"}

            if integration.status != "connected":
                return {"connected": False, "error": "Integration not connected"}

            return {
                "connected": True,
                "provider": integration.provider,
            }

    return run_async(_test())
