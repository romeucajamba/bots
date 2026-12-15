from datetime import UTC, datetime

import pytest

from apps.core.events import EventBus
from apps.core.retry import PermanentError, TransientError, retry
from apps.core.state_machine import InvalidTransition, StateMachine
from apps.core.time import work_date


def test_retry_succeeds_after_transient_failures():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise TransientError("http_503")
        return "ok"

    assert retry(flaky, max_attempts=3, sleep=lambda s: None) == "ok"
    assert len(calls) == 3


def test_retry_gives_up_at_ceiling():
    calls = []

    def always():
        calls.append(1)
        raise TransientError("timeout")

    with pytest.raises(TransientError):
        retry(always, max_attempts=3, sleep=lambda s: None)
    assert len(calls) == 3


def test_retry_never_repeats_permanent_errors():
    calls = []

    def forbidden():
        calls.append(1)
        raise PermanentError("http_403")

    with pytest.raises(PermanentError):
        retry(forbidden, max_attempts=5, sleep=lambda s: None)
    assert len(calls) == 1


def test_retry_backoff_is_capped_and_jittered():
    delays = []

    def always():
        raise TransientError("x")

    with pytest.raises(TransientError):
        retry(
            always,
            max_attempts=5,
            base_delay=1,
            max_delay=3,
            sleep=delays.append,
            rng=lambda: 1.0,
        )
    assert delays == [1, 2, 3, 3]


def test_state_machine_rejects_unknown_transition():
    sm = StateMachine({("a", "go"): "b"})
    assert sm.next_state("a", "go") == "b"
    assert not sm.can("b", "go")
    with pytest.raises(InvalidTransition):
        sm.next_state("b", "go")


def test_event_bus_isolates_failing_listener():
    bus = EventBus()
    seen = []

    class Ping: ...

    def boom(event):
        raise RuntimeError("listener bug")

    bus.subscribe(Ping, boom)
    bus.subscribe(Ping, seen.append)
    bus.publish(Ping())
    assert len(seen) == 1


def test_work_date_uses_organization_timezone():
    # 23:30 UTC on Jan 1 is already Jan 2 in Luanda (UTC+1).
    now = datetime(2026, 1, 1, 23, 30, tzinfo=UTC)
    assert work_date(now, "Africa/Luanda").isoformat() == "2026-01-02"
    assert work_date(now, "UTC").isoformat() == "2026-01-01"


def test_health_endpoint(client, db):
    response = client.get("/health/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_bootstrap_db_is_idempotent_and_preserves_data(db, monkeypatch):
    from io import StringIO

    from django.core.management import call_command

    from apps.accounts.models import User

    existing = User.objects.create_user(username="keepme", email="keep@example.com")
    monkeypatch.delenv("DJANGO_SUPERUSER_USERNAME", raising=False)
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)

    out = StringIO()
    call_command("bootstrap_db", stdout=out)
    assert "No migrations to apply" in out.getvalue()
    assert User.objects.filter(pk=existing.pk, email="keep@example.com").exists()
