"""Decides which daily steps are due. Driven by DailyConfig in the database.

Step 0 is the prompt; step n (1..max_reminders) is the n-th reminder, sent
``reminder_interval_minutes`` apart. Each (step, date) fans out at most once.
"""

import logging
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.time import organization_tz
from apps.notifications.models import ScheduledRun

from .jobs import recipient_ids
from .models import DailyConfig

logger = logging.getLogger(__name__)

# A step whose time passed longer ago than this is skipped instead of sent late
# (e.g. after a long outage), so the team is not pinged at odd hours.
GRACE = timedelta(hours=3)


def due_steps(config: DailyConfig, now: datetime) -> list[tuple[int, object]]:
    """Steps whose time has arrived and is within the grace window."""
    tz = organization_tz(config.timezone)
    local_now = now.astimezone(tz)
    today = local_now.date()
    base = datetime.combine(today, config.send_time, tzinfo=tz)
    steps = []
    for sequence in range(config.max_reminders + 1):
        due_at = base + timedelta(minutes=config.reminder_interval_minutes * sequence)
        if due_at <= local_now <= due_at + GRACE:
            steps.append((sequence, today))
    return steps


def run_due_steps(enqueue, now: datetime | None = None) -> int:
    """Fan out every due, unclaimed step. ``enqueue(member_id, date, sequence)``.

    Claim and enqueue share one transaction: if the broker is down the claim rolls
    back and the next tick retries. Re-enqueued tasks are idempotent.
    """
    config = DailyConfig.load()
    if not config.enabled:
        return 0
    now = now or timezone.now()
    queued = 0
    for sequence, work_date in due_steps(config, now):
        try:
            with transaction.atomic():
                ScheduledRun.objects.create(job=f"daily:{sequence}", business_date=work_date)
                for member_id in recipient_ids(config, work_date, sequence):
                    enqueue(member_id, work_date, sequence)
                    queued += 1
        except IntegrityError:
            continue  # already dispatched by an earlier tick
        logger.info("daily step dispatched", extra={"sequence": sequence})
    return queued
