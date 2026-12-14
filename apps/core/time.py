"""Organization-timezone helpers. Never rely on the server timezone."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


def organization_tz(name: str = "") -> ZoneInfo:
    return ZoneInfo(name or settings.ORGANIZATION_TIMEZONE)


def work_date(now: datetime | None = None, tz_name: str = "") -> date:
    """The operational date at ``now`` in the organization (or given) timezone."""
    now = now or timezone.now()
    return now.astimezone(organization_tz(tz_name)).date()
