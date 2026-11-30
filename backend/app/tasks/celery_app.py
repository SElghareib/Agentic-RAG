"""Celery application configuration for async task processing

Integrates with OpenTelemetry for distributed tracing of background tasks.
"""

from celery import Celery
from celery.signals import worker_process_init

from app.core.config import settings
from app.core.observability import init_observability

# Create Celery app
celery_app = Celery(
    "rag_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks.ingestion_task"],
)

# Configure Celery
celery_app.conf.update(
    # Task serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",

    # Timezone
    timezone="UTC",
    enable_utc=True,

    # Task execution settings
    task_track_started=True,
    # Embedding on CPU is slow, and the first task in a process also loads the model
    task_time_limit=900,
    task_soft_time_limit=840,

    # A task is acknowledged after it finishes, and re-delivered if the worker dies
    task_acks_late=True,
    task_reject_on_worker_lost=True,

    # One task at a time per worker process
    worker_prefetch_multiplier=1,

    # Result expiration (1 hour)
    result_expires=3600,
)


@worker_process_init.connect
def _init_worker_observability(**_kwargs) -> None:
    """Set up tracing inside each forked worker process.

    TracerProvider and its exporter threads do not survive fork(), so this runs
    per child process rather than at import time. init_observability also
    instruments Celery, Redis and HTTPX.
    """
    init_observability(settings.OTEL_SERVICE_NAME)
