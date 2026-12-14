"""Single place that builds the production MessageGateway. Tests patch this."""

from django.conf import settings

from apps.notifications.gateway import MessageGateway

from .gateway import DiscordRestGateway


def get_gateway() -> MessageGateway:
    return DiscordRestGateway(settings.DISCORD_BOT_TOKEN)
