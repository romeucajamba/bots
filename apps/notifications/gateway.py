"""Domain-owned messaging port (Adapter pattern).

The rest of the app imports only this interface. Vendor SDK/HTTP details and
error shapes stay inside the adapter (see apps/integrations/discord).
Implementations must raise TransientError / PermanentError from apps.core.retry.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class DailyPromptMessage:
    content: str
    action_id: str  # opaque id the interface layer maps back to the daily form


class MessageGateway(Protocol):
    def send_daily_prompt(self, discord_user_id: int, message: DailyPromptMessage) -> str:
        """Send a DM with a 'fill daily' action. Returns the external message id."""
        ...

    def send_to_channel(self, channel_id: int, content: str) -> str:
        """Post to a channel. Returns the external message id."""
        ...
