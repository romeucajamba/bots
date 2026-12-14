from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.integrations.discord.bot import OpsBot


class Command(BaseCommand):
    help = "Run the Discord bot in its own process (never inside HTTP workers)."

    def handle(self, *args, **options):
        token = settings.DISCORD_BOT_TOKEN
        if not token:
            raise CommandError("DISCORD_BOT_TOKEN is not configured")
        OpsBot().run(token)
