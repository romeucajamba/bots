from django.db import models


class NotificationKind(models.TextChoices):
    DAILY_PROMPT = "DAILY_PROMPT", "Daily prompt"
    DAILY_REMINDER = "DAILY_REMINDER", "Daily reminder"
    DAILY_REPORT = "DAILY_REPORT", "Daily report"


class DeliveryStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    SENT = "SENT", "Sent"
    FAILED = "FAILED", "Failed"
    RETRYING = "RETRYING", "Retrying"


class NotificationDelivery(models.Model):
    """One operational send. The unique key makes repeated jobs idempotent."""

    kind = models.CharField(max_length=20, choices=NotificationKind.choices)
    recipient = models.ForeignKey(
        "accounts.MemberProfile",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="deliveries",
    )
    target_id = models.CharField(
        max_length=32, blank=True, help_text="Channel or external id when not a DM."
    )
    business_date = models.DateField()
    sequence = models.PositiveSmallIntegerField(
        default=0, help_text="0 for the original send; n for the n-th reminder."
    )
    status = models.CharField(
        max_length=10, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING
    )
    attempt_count = models.PositiveIntegerField(default=0)
    external_message_id = models.CharField(max_length=32, blank=True)
    last_error_code = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "recipient", "target_id", "business_date", "sequence"],
                nulls_distinct=False,
                name="uniq_notification_delivery",
            )
        ]
        indexes = [models.Index(fields=["status", "business_date"])]

    def __str__(self) -> str:
        return f"{self.kind} {self.business_date} {self.status}"


class ScheduledRun(models.Model):
    """Marks that a scheduled step already fanned out for a business date.

    The unique key makes the periodic tick idempotent across beat restarts
    and accidental double beats.
    """

    job = models.CharField(max_length=64)
    business_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["job", "business_date"], name="uniq_scheduled_run")
        ]

    def __str__(self) -> str:
        return f"{self.job} {self.business_date}"
