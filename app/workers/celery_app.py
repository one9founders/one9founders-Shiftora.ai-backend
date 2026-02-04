from celery import Celery

from app.config import settings

celery_app = Celery(
    "shiftora",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.workers.tasks.agent_tasks",
        "app.workers.tasks.integration_tasks",
        "app.workers.tasks.notification_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,
    task_soft_time_limit=3300,
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    result_expires=86400,
    beat_schedule={
        "run-scheduled-agents": {
            "task": "app.workers.tasks.agent_tasks.run_scheduled_agents",
            "schedule": 60.0,
        },
        "refresh-integration-tokens": {
            "task": "app.workers.tasks.integration_tasks.refresh_expiring_tokens",
            "schedule": 3600.0,
        },
    },
)
