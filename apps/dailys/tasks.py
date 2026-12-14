"""Celery tasks: thin wrappers. Rules live in jobs.py / services; retry policy lives here."""

import logging
from datetime import date

from celery import shared_task

from apps.core.retry import TransientError
from apps.integrations.discord.factory import get_gateway

from . import jobs, listeners, scheduling

logger = logging.getLogger(__name__)

RETRY = {
    "autoretry_for": (TransientError,),
    "retry_backoff": 5,
    "retry_backoff_max": 600,
    "retry_jitter": True,
    "max_retries": 5,
}


@shared_task
def tick() -> int:
    """Beat entry point (every minute): fan out any step that is due."""
    return scheduling.run_due_steps(
        lambda member_id, work_date, sequence: send_prompt.delay(
            member_id, work_date.isoformat(), sequence
        )
    )


@shared_task(bind=True, **RETRY)
def send_prompt(self, member_id: int, work_date_iso: str, sequence: int = 0) -> bool:
    final = self.request.retries >= self.max_retries
    return jobs.notify_member(
        member_id,
        date.fromisoformat(work_date_iso),
        sequence,
        get_gateway(),
        raise_transient=not final,
        max_attempts=1,
    )


@shared_task(bind=True, **RETRY)
def publish_report(self, report_id: int) -> bool:
    final = self.request.retries >= self.max_retries
    return listeners.publish_to_reports_channel(report_id, get_gateway(), raise_transient=not final)
