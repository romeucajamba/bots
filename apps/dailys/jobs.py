"""Pure daily job logic. Queue tasks (tasks.py) and manual commands call these."""

import logging
from datetime import date

from apps.accounts.models import MemberProfile
from apps.notifications.gateway import MessageGateway
from apps.notifications.services import send_daily_prompt

from .models import DailyConfig, DailyReport
from .services import SUBMITTED_STATES, is_eligible

logger = logging.getLogger(__name__)


def recipient_ids(config: DailyConfig, work_date: date, sequence: int) -> list[int]:
    """Members to notify for ``sequence`` (0 = prompt, n = n-th reminder)."""
    submitted = set()
    if sequence > 0:
        submitted = set(
            DailyReport.objects.filter(
                work_date=work_date, status__in=SUBMITTED_STATES
            ).values_list("member_id", flat=True)
        )
    return [
        m.pk
        for m in MemberProfile.objects.filter(is_active=True, discord_user_id__isnull=False)
        if is_eligible(m, config) and m.pk not in submitted
    ]


def notify_member(
    member_id: int,
    work_date: date,
    sequence: int,
    gateway: MessageGateway,
    *,
    raise_transient: bool,
    max_attempts: int = 3,
) -> bool:
    """Send one prompt/reminder. Re-checks state at send time, so a late task is harmless."""
    config = DailyConfig.load()
    member = MemberProfile.objects.filter(pk=member_id).first()
    if member is None or not config.enabled or not is_eligible(member, config):
        return False
    if (
        sequence > 0
        and DailyReport.objects.filter(
            member=member, work_date=work_date, status__in=SUBMITTED_STATES
        ).exists()
    ):
        return False  # submitted since the fan-out: no reminder
    return send_daily_prompt(
        member,
        work_date,
        gateway,
        sequence=sequence,
        raise_transient=raise_transient,
        max_attempts=max_attempts,
    )
