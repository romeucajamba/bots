from datetime import UTC, date, datetime, time

import pytest
from kombu.exceptions import OperationalError

from apps.core.retry import TransientError
from apps.dailys import scheduling, tasks
from apps.dailys.models import DailyConfig
from apps.notifications.models import DeliveryStatus, NotificationDelivery, ScheduledRun

# Organization timezone is Africa/Luanda (UTC+1); the prompt is at 09:00 local = 08:00 UTC.
D = date(2026, 3, 2)


@pytest.fixture
def config(db):
    cfg = DailyConfig.load()
    cfg.send_time = time(9, 0)
    cfg.max_reminders = 2
    cfg.reminder_interval_minutes = 120
    cfg.save()
    return cfg


def at(h, m=0, day=2):
    return datetime(2026, 3, day, h, m, tzinfo=UTC)


def test_nothing_due_before_send_time(config):
    assert scheduling.due_steps(config, at(7, 59)) == []


def test_prompt_then_reminders_follow_interval(config):
    assert [s for s, _ in scheduling.due_steps(config, at(8, 0))] == [0]
    assert [s for s, _ in scheduling.due_steps(config, at(10, 0))] == [0, 1]  # 11:00 local
    assert [s for s, _ in scheduling.due_steps(config, at(12, 0))] == [1, 2]  # prompt past grace


def test_steps_past_grace_window_are_skipped(config):
    assert scheduling.due_steps(config, at(23, 0)) == []


def test_local_date_follows_organization_timezone(config):
    cfg = config
    cfg.send_time = time(0, 30)  # 00:30 Luanda = 23:30 UTC previous day
    cfg.save()
    (step, work_date), *_ = scheduling.due_steps(cfg, at(23, 45, day=1))
    assert (step, work_date) == (0, D)


def test_run_due_steps_fans_out_once(config, make_member):
    a, b = make_member(), make_member()
    queued = []
    enqueue = lambda m, d, s: queued.append((m, d, s))  # noqa: E731
    assert scheduling.run_due_steps(enqueue, at(8, 5)) == 2
    assert scheduling.run_due_steps(enqueue, at(8, 6)) == 0  # next tick: already claimed
    assert {m for m, _, _ in queued} == {a.pk, b.pk}
    assert ScheduledRun.objects.filter(job="daily:0", business_date=D).count() == 1


def test_broker_failure_releases_the_claim(config, make_member):
    make_member()

    def broken(*args):
        raise OperationalError("broker down")

    with pytest.raises(OperationalError):
        scheduling.run_due_steps(broken, at(8, 5))
    assert ScheduledRun.objects.count() == 0
    assert scheduling.run_due_steps(lambda *a: None, at(8, 6)) == 1  # retried on next tick


def test_disabled_config_dispatches_nothing(config, make_member):
    make_member()
    config.enabled = False
    config.save()
    assert scheduling.run_due_steps(lambda *a: None, at(8, 5)) == 0


def test_tick_task_delivers_prompts_end_to_end(config, make_member, gateway, monkeypatch):
    dev = make_member()
    monkeypatch.setattr("django.utils.timezone.now", lambda: at(8, 5))
    assert tasks.tick() == 1
    assert gateway.prompts == [(dev.discord_user_id, "daily:open:2026-03-02")]
    tasks.tick()  # repeated beat: nothing new
    assert len(gateway.prompts) == 1


def run_send(dev, retries):
    return tasks.send_prompt.apply(args=(dev.pk, D.isoformat(), 0), retries=retries, throw=False)


def test_transient_failure_is_retried_by_the_queue(config, make_member, gateway):
    dev = make_member()
    gateway.errors = [TransientError("http_503")]
    # Eager mode re-runs the autoretry right away: attempt 1 fails, attempt 2 succeeds.
    result = run_send(dev, retries=0)
    assert result.state == "SUCCESS" and result.result is True
    assert NotificationDelivery.objects.get().status == DeliveryStatus.SENT
    assert len(gateway.prompts) == 1


def test_last_attempt_ends_as_failed_without_sleeping(config, make_member, gateway, monkeypatch):
    dev = make_member()
    gateway.errors = [TransientError("http_503")]
    monkeypatch.setattr("time.sleep", lambda s: pytest.fail("worker must not sleep"))
    result = run_send(dev, retries=tasks.send_prompt.max_retries)
    assert result.result is False
    delivery = NotificationDelivery.objects.get()
    assert delivery.status == DeliveryStatus.FAILED
    assert delivery.last_error_code == "http_503"
    assert gateway.prompts == []


def test_permanent_failure_is_never_retried(config, make_member, gateway):
    from apps.core.retry import PermanentError

    dev = make_member()
    gateway.errors = [PermanentError("dm_closed")]
    result = run_send(dev, retries=0)
    assert result.state == "SUCCESS" and result.result is False
    assert NotificationDelivery.objects.get().status == DeliveryStatus.FAILED
