from datetime import date

import pytest

from apps.core.retry import PermanentError, TransientError
from apps.notifications.models import DeliveryStatus, NotificationKind
from apps.notifications.services import deliver, get_or_create_delivery

DAY = date(2026, 3, 2)


def make(kind=NotificationKind.DAILY_PROMPT, **kw):
    return get_or_create_delivery(kind=kind, business_date=DAY, **kw)


def test_get_or_create_is_idempotent_for_channel_targets(db):
    a = make(NotificationKind.DAILY_REPORT, target_id="55")
    b = make(NotificationKind.DAILY_REPORT, target_id="55")
    assert a.pk == b.pk  # recipient NULL still deduplicates


def test_deliver_retries_transient_then_marks_sent(db, no_sleep):
    delivery = make()
    errors = [TransientError("http_503"), TransientError("timeout")]

    def send():
        if errors:
            raise errors.pop(0)
        return "msg1"

    assert deliver(delivery, send, max_attempts=3)
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.SENT
    assert delivery.attempt_count == 3
    assert delivery.external_message_id == "msg1"
    assert delivery.sent_at is not None


def test_deliver_skips_already_sent(db):
    delivery = make()
    deliver(delivery, lambda: "m1")
    calls = []
    assert deliver(delivery, lambda: calls.append(1) or "m2")
    assert calls == []


def test_permanent_failure_is_recorded_without_retry(db):
    delivery = make()
    calls = []

    def send():
        calls.append(1)
        raise PermanentError("http_403")

    assert not deliver(delivery, send, max_attempts=5)
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.FAILED
    assert delivery.last_error_code == "http_403"
    assert len(calls) == 1


def test_failed_delivery_can_be_reprocessed(db):
    delivery = make()
    deliver(delivery, lambda: (_ for _ in ()).throw(PermanentError("dm_closed")))
    assert deliver(delivery, lambda: "m9")
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.SENT
    assert delivery.last_error_code == ""


def test_queue_mode_reraises_transient_and_marks_retrying(db):
    delivery = make()

    def send():
        raise TransientError("http_503")

    with pytest.raises(TransientError):
        deliver(delivery, send, raise_transient=True, max_attempts=1)
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.RETRYING
    assert delivery.last_error_code == "http_503"
    # The queue retries: the same delivery then completes without duplicating.
    assert deliver(delivery, lambda: "m1", raise_transient=True, max_attempts=1)
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.SENT
    assert delivery.attempt_count == 2


def test_queue_mode_final_attempt_ends_failed(db):
    delivery = make()

    def send():
        raise TransientError("timeout")

    assert not deliver(delivery, send, raise_transient=False, max_attempts=1)
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.FAILED
