"""Read models for the dashboard. Counts distinguish "not submitted" from "unknown"."""

from dataclasses import dataclass
from datetime import date

from apps.accounts.models import MemberProfile
from apps.dailys.models import BlockerStatus, DailyConfig, DailyReport
from apps.dailys.services import SUBMITTED_STATES, is_eligible
from apps.notifications.models import DeliveryStatus, NotificationDelivery


@dataclass(frozen=True)
class DaySummary:
    work_date: date
    eligible: int
    submitted: int
    awaiting: int  # eligible and not submitted yet; says nothing about absence or effort
    needs_help: int
    blocked: int


def day_summary(work_date: date) -> DaySummary:
    config = DailyConfig.load()
    eligible_ids = {
        m.pk for m in MemberProfile.objects.filter(is_active=True) if is_eligible(m, config)
    }
    reports = DailyReport.objects.filter(
        work_date=work_date, status__in=SUBMITTED_STATES, member_id__in=eligible_ids
    )
    submitted = reports.count()
    return DaySummary(
        work_date=work_date,
        eligible=len(eligible_ids),
        submitted=submitted,
        awaiting=len(eligible_ids) - submitted,
        needs_help=reports.filter(blocker_status=BlockerStatus.NEEDS_HELP).count(),
        blocked=reports.filter(blocker_status=BlockerStatus.BLOCKED).count(),
    )


def dailys_for(work_date: date, *, member: MemberProfile | None = None):
    qs = DailyReport.objects.filter(work_date=work_date, status__in=SUBMITTED_STATES)
    if member is not None:
        qs = qs.filter(member=member)
    return qs.select_related("member")


def failed_deliveries(work_date: date):
    return NotificationDelivery.objects.filter(
        business_date=work_date, status=DeliveryStatus.FAILED
    ).select_related("recipient")
