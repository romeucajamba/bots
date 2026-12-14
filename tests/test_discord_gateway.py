import httpx
import pytest

from apps.core.retry import PermanentError, TransientError
from apps.integrations.discord.gateway import DiscordRestGateway
from apps.notifications.gateway import DailyPromptMessage

MSG = DailyPromptMessage(content="hi", action_id="daily:open:2026-03-02")


def gw(handler):
    client = httpx.Client(base_url="https://discord.test", transport=httpx.MockTransport(handler))
    return DiscordRestGateway("token", client=client)


def test_dm_flow_returns_message_id():
    def handler(request):
        if request.url.path == "/users/@me/channels":
            return httpx.Response(200, json={"id": "ch1"})
        assert request.url.path == "/channels/ch1/messages"
        return httpx.Response(200, json={"id": "msg1"})

    assert gw(handler).send_daily_prompt(1, MSG) == "msg1"


@pytest.mark.parametrize("status", [429, 500, 503])
def test_rate_limit_and_5xx_are_transient(status):
    with pytest.raises(TransientError):
        gw(lambda r: httpx.Response(status, json={})).send_to_channel(1, "x")


def test_timeout_is_transient():
    def handler(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(TransientError):
        gw(handler).send_to_channel(1, "x")


def test_closed_dms_are_permanent_with_clear_code():
    with pytest.raises(PermanentError, match="dm_closed"):
        gw(lambda r: httpx.Response(403, json={"code": 50007})).send_daily_prompt(1, MSG)


def test_client_errors_are_permanent():
    with pytest.raises(PermanentError, match="http_404"):
        gw(lambda r: httpx.Response(404, json={})).send_to_channel(1, "x")


def test_missing_token_fails_fast():
    with pytest.raises(ValueError):
        DiscordRestGateway("")
