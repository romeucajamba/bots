"""Daily use cases. Discord handlers stay thin and call these."""

import logging
from dataclasses import dataclass
from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import MemberProfile
from apps.core.events import bus
from apps.core.state_machine import StateMachine

from .models import BlockerStatus, DailyConfig, DailyReport, DailyStatus

logger = logging.getLogger(__name__)

# Edit-after-submit policy is an open decision (DECISIONS.md #7): default is
# "editable until reviewed", expressed as a SUBMITTED -> SUBMITTED transition.
DAILY_FLOW = StateMachine(
    {
        (DailyStatus.DRAFT, "submit"): DailyStatus.SUBMITTED,
        (DailyStatus.SUBMITTED, "submit"): DailyStatus.SUBMITTED,
        (DailyStatus.SUBMITTED, "review"): DailyStatus.REVIEWED,
        (DailyStatus.DRAFT, "cancel"): DailyStatus.CANCELLED,
        (DailyStatus.SUBMITTED, "cancel"): DailyStatus.CANCELLED,
    }
)

SUBMITTED_STATES = (DailyStatus.SUBMITTED, DailyStatus.REVIEWED)

MAX_COMPLETED = 2000
MAX_PRIORITIES = 2000
MAX_NOTES = 1000


class DailyValidationError(ValueError):
    pass


class NotEligible(PermissionError):
    pass


@dataclass(frozen=True)
class DailyReportSubmitted:
    report_id: int
    member_id: int
    work_date: date
    blocker_status: str


@dataclass(frozen=True)
class DailyInput:
    completed_work: str
    next_priorities: str = ""
    blocker_status: str = BlockerStatus.NONE
    team_notes: str = ""


def _validate(data: DailyInput) -> DailyInput:
    completed = data.completed_work.strip()
    if not completed:
        raise DailyValidationError("completed_work is required")
    if len(completed) > MAX_COMPLETED:
        raise DailyValidationError("completed_work too long")
    if len(data.next_priorities) > MAX_PRIORITIES or len(data.team_notes) > MAX_NOTES:
        raise DailyValidationError("text too long")
    if data.blocker_status not in BlockerStatus.values:
        raise DailyValidationError("invalid blocker_status")
    return DailyInput(
        completed, data.next_priorities.strip(), data.blocker_status, data.team_notes.strip()
    )


def member_for_discord_user(discord_user_id: int) -> MemberProfile:
    """Resolve an interaction author. Permissions are checked here, not by Discord roles."""
    try:
        member = MemberProfile.objects.get(discord_user_id=discord_user_id)
    except MemberProfile.DoesNotExist:
        raise NotEligible("discord user is not linked to a member") from None
    if not member.is_active:
        raise NotEligible("member is inactive")
    return member


def is_eligible(member: MemberProfile, config: DailyConfig | None = None) -> bool:
    config = config or DailyConfig.load()
    return member.is_active and member.role in config.eligible_roles


@transaction.atomic
def submit_daily(member: MemberProfile, work_date: date, data: DailyInput) -> DailyReport:
    """Create or update the member's daily for ``work_date`` and mark it submitted.

    Safe to call twice: one row per (member, date). Persisted before any event is
    published, so a failing listener (e.g. channel publication) never loses it.
    """
    data = _validate(data)
    report, _ = DailyReport.objects.select_for_update().get_or_create(
        member=member, work_date=work_date, defaults={"completed_work": data.completed_work}
    )
    report.status = DAILY_FLOW.next_state(report.status, "submit")
    report.completed_work = data.completed_work
    report.next_priorities = data.next_priorities
    report.blocker_status = data.blocker_status
    report.team_notes = data.team_notes
    report.submitted_at = timezone.now()
    report.save()
    event = DailyReportSubmitted(report.pk, member.pk, work_date, report.blocker_status)
    transaction.on_commit(lambda: bus.publish(event))
    return report


def render_report(report: DailyReport) -> str:
    lines = [
        f"**Daily de {report.member.display_name}** — {report.work_date:%d/%m/%Y}",
        f"**Feito:** {report.completed_work}",
    ]
    if report.next_priorities:
        lines.append(f"**Próximas prioridades:** {report.next_priorities}")
    lines.append(f"**Bloqueio:** {BlockerStatus(report.blocker_status).label}")
    if report.team_notes:
        lines.append(f"**Notas:** {report.team_notes}")
    return "\n".join(lines)
