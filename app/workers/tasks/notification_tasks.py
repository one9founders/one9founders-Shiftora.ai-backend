import asyncio

from app.workers.celery_app import celery_app


def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task
def send_email_notification(to_email: str, subject: str, body: str, html_body: str = None):
    async def _send():
        from app.services.notification_service import NotificationService

        service = NotificationService()
        success = await service.send_email(
            to_email=to_email,
            subject=subject,
            body=body,
            html_body=html_body,
        )

        return {"sent": success, "to": to_email}

    return run_async(_send())


@celery_app.task
def send_agent_error_notification(agent_instance_id: str, error_message: str):
    async def _send():
        from uuid import UUID

        from app.core.database import async_session_maker
        from app.services.agent_service import AgentService
        from app.services.notification_service import NotificationService

        async with async_session_maker() as db:
            agent_service = AgentService(db)
            instance = await agent_service.get_instance(UUID(agent_instance_id))

            if not instance:
                return {"sent": False, "error": "Agent not found"}

            notification_service = NotificationService()
            await notification_service.send_agent_error(instance, error_message)

            return {"sent": True, "agent": instance.name}

    return run_async(_send())


@celery_app.task
def send_welcome_email(user_id: str):
    async def _send():
        from uuid import UUID

        from app.core.database import async_session_maker
        from app.services.notification_service import NotificationService
        from app.services.user_service import UserService

        async with async_session_maker() as db:
            user_service = UserService(db)
            user = await user_service.get_by_id(UUID(user_id))

            if not user:
                return {"sent": False, "error": "User not found"}

            notification_service = NotificationService()
            await notification_service.send_welcome_email(user)

            return {"sent": True, "email": user.email}

    return run_async(_send())


@celery_app.task
def send_webhook_notification(webhook_url: str, event_type: str, payload: dict):
    async def _send():
        import hashlib
        import hmac
        import json

        import httpx

        body = json.dumps(payload)
        signature = hmac.new(b"webhook_secret", body.encode(), hashlib.sha256).hexdigest()

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    webhook_url,
                    json=payload,
                    headers={
                        "Content-Type": "application/json",
                        "X-Shiftora-Signature": signature,
                        "X-Shiftora-Event": event_type,
                    },
                    timeout=30.0,
                )
                return {
                    "sent": True,
                    "status_code": response.status_code,
                    "url": webhook_url,
                }
            except Exception as e:
                return {"sent": False, "error": str(e), "url": webhook_url}

    return run_async(_send())
