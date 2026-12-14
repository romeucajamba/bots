"""Discord REST adapter implementing apps.notifications.gateway.MessageGateway.

Uses plain HTTPS so schedulers/workers can send without holding a gateway
connection. Vendor errors are translated to TransientError/PermanentError.
"""

import httpx

from apps.core.retry import PermanentError, TransientError
from apps.notifications.gateway import DailyPromptMessage

API = "https://discord.com/api/v10"
CANNOT_DM_CODE = 50007


class DiscordRestGateway:
    def __init__(self, token: str, *, client: httpx.Client | None = None, timeout: float = 10.0):
        if not token:
            raise ValueError("DISCORD_BOT_TOKEN is not configured")
        self._client = client or httpx.Client(
            base_url=API,
            timeout=timeout,
            headers={"Authorization": f"Bot {token}"},
        )

    def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise TransientError("timeout") from exc
        except httpx.TransportError as exc:
            raise TransientError("transport_error") from exc
        if response.status_code == 429 or response.status_code >= 500:
            raise TransientError(f"http_{response.status_code}")
        if response.status_code >= 400:
            code = _error_code(response)
            raise PermanentError(
                "dm_closed" if code == CANNOT_DM_CODE else f"http_{response.status_code}"
            )
        return response.json()

    def send_daily_prompt(self, discord_user_id: int, message: DailyPromptMessage) -> str:
        channel = self._request(
            "POST", "/users/@me/channels", json={"recipient_id": str(discord_user_id)}
        )
        body = {
            "content": message.content,
            "components": [
                {
                    "type": 1,
                    "components": [
                        {
                            "type": 2,
                            "style": 1,
                            "label": "Preencher daily",
                            "custom_id": message.action_id,
                        }
                    ],
                }
            ],
        }
        return self._request("POST", f"/channels/{channel['id']}/messages", json=body)["id"]

    def send_to_channel(self, channel_id: int, content: str) -> str:
        body = {"content": content, "allowed_mentions": {"parse": []}}
        return self._request("POST", f"/channels/{channel_id}/messages", json=body)["id"]


def _error_code(response: httpx.Response) -> int | None:
    try:
        return response.json().get("code")
    except ValueError:
        return None
