"""Reactions to DailyReportSubmitted. Registered once by DailysConfig.ready()."""

import logging

from apps.core.events import bus
from apps.notifications.gateway import MessageGateway
from apps.notifications.models import NotificationKind
from apps.notifications.services import deliver, get_or_create_delivery

from .models import DailyConfig, DailyReport
from .services import DailyReportSubmitted, render_report

logger = logging.getLogger(__name__)


def publish_to_reports_channel(
    report_id: int,
    gateway: MessageGateway,
    *,
    raise_transient: bool = False,
    max_attempts: int = 3,
) -> bool:
    """Post a submitted daily to the reports channel once; safe to repeat."""
    report = DailyReport.objects.select_related("member").get(pk=report_id)
    channel_id = DailyConfig.load().reports_channel_id
    if not channel_id:
        return False  # publication is optional
    delivery = get_or_create_delivery(
        kind=NotificationKind.DAILY_REPORT,
        business_date=report.work_date,
        recipient=report.member,
        target_id=str(channel_id),
    )
    return deliver(
        delivery,
        lambda: gateway.send_to_channel(channel_id, render_report(report)),
        raise_transient=raise_transient,
        max_attempts=max_attempts,
    )


def enqueue_publication(event: DailyReportSubmitted) -> None:
    from .tasks import publish_report

    publish_report.delay(event.report_id)


def register() -> None:
    bus.subscribe(DailyReportSubmitted, enqueue_publication)
