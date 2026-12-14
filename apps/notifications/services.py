"""Idempotent delivery orchestration. Handlers/schedulers call these; no rules elsewhere."""

import logging
from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.core.retry import PermanentError, TransientError, retry

from .gateway import MessageGateway
from .models import DeliveryStatus, NotificationDelivery, NotificationKind

logger = logging.getLogger(__name__)


def get_or_create_delivery(
    *, kind: str, business_date: date, recipient=None, target_id: str = "", sequence: int = 0
) -> NotificationDelivery:
    delivery, _ = NotificationDelivery.objects.get_or_create(
        kind=kind,
        recipient=recipient,
        target_id=target_id,
        business_date=business_date,
        sequence=sequence,
    )
    return delivery


def deliver(
    delivery: NotificationDelivery,
    send,
    *,
    max_attempts: int = 3,
    raise_transient: bool = False,
    **retry_kwargs,
) -> bool:
    """Run ``send() -> external_message_id`` once per delivery and record the outcome.

    Already-SENT deliveries are skipped, so a repeated job never duplicates a message.
    FAILED ones are retried only when called again explicitly (reprocess).
    Returns True if the delivery is SENT afterwards.

    With ``raise_transient`` the caller (a queue worker) owns retrying: a TransientError
    leaves the delivery RETRYING and is re-raised. Callers pass ``raise_transient=False``
    on the last attempt so it ends FAILED instead. Workers should also pass
    ``max_attempts=1`` so a task never sleeps inside the worker.
    """
    with transaction.atomic():
        delivery = NotificationDelivery.objects.select_for_update().get(pk=delivery.pk)
        if delivery.status == DeliveryStatus.SENT:
            return True
        delivery.status = (
            DeliveryStatus.RETRYING if delivery.attempt_count else DeliveryStatus.PENDING
        )
        delivery.save(update_fields=["status", "updated_at"])

    attempts = 0

    def attempt() -> str:
        nonlocal attempts
        attempts += 1
        return send()

    try:
        message_id = retry(attempt, max_attempts=max_attempts, **retry_kwargs)
    except (TransientError, PermanentError) as exc:
        will_retry = raise_transient and isinstance(exc, TransientError)
        delivery.status = DeliveryStatus.RETRYING if will_retry else DeliveryStatus.FAILED
        delivery.last_error_code = type(exc).__name__ if not exc.args else str(exc.args[0])[:64]
        delivery.attempt_count += attempts
        delivery.save(update_fields=["status", "last_error_code", "attempt_count", "updated_at"])
        logger.warning("delivery failed", extra={"delivery": delivery.pk, "kind": delivery.kind})
        if will_retry:
            raise
        return False

    delivery.status = DeliveryStatus.SENT
    delivery.external_message_id = str(message_id)
    delivery.last_error_code = ""
    delivery.attempt_count += attempts
    delivery.sent_at = timezone.now()
    delivery.save(
        update_fields=[
            "status",
            "external_message_id",
            "last_error_code",
            "attempt_count",
            "sent_at",
            "updated_at",
        ]
    )
    return True


def send_daily_prompt(
    member,
    business_date: date,
    gateway: MessageGateway,
    *,
    sequence: int = 0,
    raise_transient: bool = False,
    max_attempts: int = 3,
) -> bool:
    from .gateway import DailyPromptMessage

    if member.discord_user_id is None:
        return False  # not linked yet: a config gap, not a failed delivery
    kind = NotificationKind.DAILY_REMINDER if sequence else NotificationKind.DAILY_PROMPT
    delivery = get_or_create_delivery(
        kind=kind, business_date=business_date, recipient=member, sequence=sequence
    )
    message = DailyPromptMessage(
        content=f"Olá {member.display_name}! Hora do daily de {business_date:%d/%m/%Y}.",
        action_id=f"daily:open:{business_date.isoformat()}",
    )
    return deliver(
        delivery,
        lambda: gateway.send_daily_prompt(member.discord_user_id, message),
        raise_transient=raise_transient,
        max_attempts=max_attempts,
    )
