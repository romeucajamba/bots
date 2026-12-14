from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.dailys.listeners import publish_to_reports_channel
from apps.dailys.models import DailyReport
from apps.integrations.discord.factory import get_gateway
from apps.notifications.models import DeliveryStatus, NotificationDelivery, NotificationKind


class Command(BaseCommand):
    help = "Retry FAILED daily report publications (explicit, idempotent)."

    def handle(self, *args, **options):
        if not settings.DISCORD_BOT_TOKEN:
            raise CommandError("DISCORD_BOT_TOKEN is not configured")
        gateway = get_gateway()
        failed = NotificationDelivery.objects.filter(
            kind=NotificationKind.DAILY_REPORT, status=DeliveryStatus.FAILED
        )
        done = 0
        for delivery in failed:
            report = DailyReport.objects.filter(
                member=delivery.recipient, work_date=delivery.business_date
            ).first()
            if report and publish_to_reports_channel(report.pk, gateway):
                done += 1
        self.stdout.write(f"republished {done}/{failed.count()}")
