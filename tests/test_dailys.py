from datetime import date

import pytest

from apps.accounts.models import MemberRole
from apps.core.events import bus
from apps.core.retry import PermanentError
from apps.core.state_machine import InvalidTransition
from apps.dailys import jobs, listeners
from apps.dailys.models import DailyReport, DailyStatus
from apps.dailys.services import (
    DailyInput,
    DailyReportSubmitted,
    DailyValidationError,
    NotEligible,
    member_for_discord_user,
    submit_daily,
)
from apps.notifications.models import DeliveryStatus, NotificationDelivery, NotificationKind

DAY = date(2026, 3, 2)


def test_submit_creates_submitted_report(make_member):
    member = make_member()
    report = submit_daily(member, DAY, DailyInput("did things", "next"))
    assert report.status == DailyStatus.SUBMITTED
    assert report.submitted_at is not None


def test_submit_twice_updates_same_row(make_member):
    member = make_member()
    submit_daily(member, DAY, DailyInput("first"))
    submit_daily(member, DAY, DailyInput("second"))
    assert DailyReport.objects.filter(member=member, work_date=DAY).count() == 1
    assert DailyReport.objects.get().completed_work == "second"


@pytest.mark.parametrize(
    "data",
    [
        DailyInput("   "),
        DailyInput("x" * 2001),
        DailyInput("ok", blocker_status="WHATEVER"),
    ],
)
def test_submit_validates_input(make_member, data):
    with pytest.raises(DailyValidationError):
        submit_daily(make_member(), DAY, data)
    assert DailyReport.objects.count() == 0


def test_reviewed_daily_cannot_be_resubmitted(make_member):
    member = make_member()
    report = submit_daily(member, DAY, DailyInput("done"))
    report.status = DailyStatus.REVIEWED
    report.save()
    with pytest.raises(InvalidTransition):
        submit_daily(member, DAY, DailyInput("edit"))


def test_unlinked_and_inactive_members_are_rejected(make_member):
    make_member(discord_id=77, active=False)
    with pytest.raises(NotEligible):
        member_for_discord_user(77)
    with pytest.raises(NotEligible):
        member_for_discord_user(999)


def test_submit_publishes_event_after_commit(make_member, django_capture_on_commit_callbacks):
    seen = []
    bus.subscribe(DailyReportSubmitted, seen.append)
    member = make_member()
    with django_capture_on_commit_callbacks(execute=True):
        submit_daily(member, DAY, DailyInput("done", blocker_status="BLOCKED"))
    assert len(seen) == 1
    assert seen[0].blocker_status == "BLOCKED"


def test_submit_enqueues_publication(make_member, gateway, django_capture_on_commit_callbacks):
    from apps.dailys.models import DailyConfig

    cfg = DailyConfig.load()
    cfg.reports_channel_id = 555
    cfg.save()
    member = make_member()
    with django_capture_on_commit_callbacks(execute=True):
        submit_daily(member, DAY, DailyInput("done"))
    assert len(gateway.channel_posts) == 1
    assert gateway.channel_posts[0][0] == 555


def test_publication_failure_keeps_submission(
    make_member, gateway, django_capture_on_commit_callbacks
):
    from apps.dailys.models import DailyConfig

    cfg = DailyConfig.load()
    cfg.reports_channel_id = 555
    cfg.save()
    gateway.errors = [PermanentError("http_403")]
    member = make_member()
    with django_capture_on_commit_callbacks(execute=True):
        submit_daily(member, DAY, DailyInput("done"))
    assert DailyReport.objects.filter(member=member).exists()
    delivery = NotificationDelivery.objects.get(kind=NotificationKind.DAILY_REPORT)
    assert delivery.status == DeliveryStatus.FAILED
    # Reprocess publishes once and never duplicates afterwards.
    report = DailyReport.objects.get()
    assert listeners.publish_to_reports_channel(report.pk, gateway)
    assert listeners.publish_to_reports_channel(report.pk, gateway)
    assert len(gateway.channel_posts) == 1


def test_recipients_are_selective(make_member):
    from apps.dailys.models import DailyConfig

    dev = make_member()
    make_member(role=MemberRole.CEO)  # not eligible by default
    make_member(active=False)
    make_member(discord_id=None)  # not linked yet
    assert jobs.recipient_ids(DailyConfig.load(), DAY, 0) == [dev.pk]


def test_notify_member_is_idempotent(make_member, gateway):
    dev = make_member()
    assert jobs.notify_member(dev.pk, DAY, 0, gateway, raise_transient=False)
    assert jobs.notify_member(dev.pk, DAY, 0, gateway, raise_transient=False)
    assert len(gateway.prompts) == 1  # repeated task, DM sent once
    assert gateway.prompts[0] == (dev.discord_user_id, "daily:open:2026-03-02")


def test_failed_dm_is_not_a_missing_daily(make_member, gateway):
    gateway.errors = [PermanentError("dm_closed")]
    member = make_member()
    jobs.notify_member(member.pk, DAY, 0, gateway, raise_transient=False)
    delivery = NotificationDelivery.objects.get()
    assert delivery.status == DeliveryStatus.FAILED
    assert delivery.last_error_code == "dm_closed"
    assert not DailyReport.objects.filter(member=member).exists()


def test_reminder_skipped_once_submitted(make_member, gateway):
    from apps.dailys.models import DailyConfig

    done, pending = make_member(), make_member()
    submit_daily(done, DAY, DailyInput("done"))
    assert jobs.recipient_ids(DailyConfig.load(), DAY, 1) == [pending.pk]
    # Submitted between fan-out and send: the task re-checks and sends nothing.
    assert not jobs.notify_member(done.pk, DAY, 1, gateway, raise_transient=False)
    assert gateway.prompts == []
