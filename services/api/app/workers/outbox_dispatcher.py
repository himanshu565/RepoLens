import logging
import os
from collections.abc import Callable
from threading import Event

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models import OutboxEvent
from app.models.repository import utc_now
from app.workers.celery_app import INGESTION_TASK_NAME, celery_app

logger = logging.getLogger(__name__)

POLL_INTERVAL_SECONDS = 5
DISPATCH_BATCH_SIZE = 50


def publish_ingestion_job(job_id: str) -> None:
    broker_url = os.environ.get("CELERY_BROKER_URL")
    if not broker_url:
        raise RuntimeError("CELERY_BROKER_URL must be configured before dispatching outbox events.")

    celery_app.conf.broker_url = broker_url
    celery_app.send_task(
        INGESTION_TASK_NAME,
        args=[job_id],
        task_id=job_id,
    )


def dispatch_pending_events(
    session: Session,
    publish: Callable[[str], None] = publish_ingestion_job,
    batch_size: int = DISPATCH_BATCH_SIZE,
) -> int:
    if batch_size < 1:
        raise ValueError("batch_size must be greater than zero.")

    dispatched_count = 0
    try:
        events = session.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.dispatched_at.is_(None))
            .order_by(OutboxEvent.created_at, OutboxEvent.id)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        ).all()

        for event in events:
            try:
                publish(str(event.ingestion_job_id))
            except Exception:
                event.attempt_count += 1
                logger.exception(
                    "Outbox dispatch failed for event %s and job %s.",
                    event.id,
                    event.ingestion_job_id,
                )
            else:
                event.attempt_count += 1
                event.dispatched_at = utc_now()
                dispatched_count += 1

        session.commit()
    except Exception:
        session.rollback()
        raise

    return dispatched_count


def run_outbox_dispatcher(stop_event: Event) -> None:
    while not stop_event.is_set():
        try:
            with Session(get_engine()) as session:
                dispatch_pending_events(session)
        except Exception:
            logger.exception("Outbox dispatch poll failed.")
        stop_event.wait(POLL_INTERVAL_SECONDS)
