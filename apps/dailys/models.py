from django.conf import settings
from django.db import models

from apps.accounts.models import MemberRole


class DailyConfig(models.Model):
    """Organization daily settings. A single row is enough for now."""

    enabled = models.BooleanField(default=True)
    send_time = models.TimeField(help_text="Local time in `timezone`.")
    timezone = models.CharField(
        max_length=64, blank=True, help_text="Empty uses the organization timezone."
    )
    max_reminders = models.PositiveSmallIntegerField(default=2)
    reminder_interval_minutes = models.PositiveSmallIntegerField(
        default=120, help_text="Minutes between the prompt and each reminder."
    )
    reports_channel_id = models.BigIntegerField(null=True, blank=True)
    eligible_roles = models.JSONField(default=list, help_text="Roles that receive the daily.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Daily at {self.send_time}"

    @classmethod
    def load(cls) -> "DailyConfig":
        """Return the config row, creating it from settings defaults on first use."""
        from datetime import time

        obj = cls.objects.first()
        if obj is None:
            hour, minute = (int(p) for p in settings.DAILY_SEND_TIME.split(":"))
            obj = cls.objects.create(
                send_time=time(hour, minute),
                max_reminders=settings.DAILY_MAX_REMINDERS,
                reports_channel_id=settings.DISCORD_REPORTS_CHANNEL_ID or None,
                eligible_roles=[MemberRole.DEVELOPER, MemberRole.TECH_LEAD],
            )
        return obj


class BlockerStatus(models.TextChoices):
    NONE = "NONE", "No blocker"
    NEEDS_HELP = "NEEDS_HELP", "Needs help"
    BLOCKED = "BLOCKED", "Blocked"


class DailyStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SUBMITTED = "SUBMITTED", "Submitted"
    REVIEWED = "REVIEWED", "Reviewed"
    CANCELLED = "CANCELLED", "Cancelled"


class DailyReport(models.Model):
    member = models.ForeignKey(
        "accounts.MemberProfile", on_delete=models.CASCADE, related_name="dailys"
    )
    work_date = models.DateField()
    completed_work = models.TextField(max_length=2000)
    next_priorities = models.TextField(max_length=2000, blank=True)
    blocker_status = models.CharField(
        max_length=12, choices=BlockerStatus.choices, default=BlockerStatus.NONE
    )
    team_notes = models.TextField(max_length=1000, blank=True)
    status = models.CharField(max_length=10, choices=DailyStatus.choices, default=DailyStatus.DRAFT)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["member", "work_date"], name="uniq_daily_member_date")
        ]
        ordering = ["-work_date", "member__display_name"]

    def __str__(self) -> str:
        return f"{self.member} {self.work_date} {self.status}"
