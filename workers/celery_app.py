"""Celery application configuration with Redis broker and eager local fallback."""
from celery import Celery
from database.config import get_settings

settings = get_settings()

celery_app = Celery(
    "aim_outbound_workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone=settings.DEFAULT_TIMEZONE,
    enable_utc=True,
    task_always_eager=settings.CELERY_ALWAYS_EAGER,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
