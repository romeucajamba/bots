import pytest

from apps.accounts.models import MemberProfile, MemberRole, User
from apps.core.events import bus
from apps.core.retry import PermanentError, TransientError


class FakeGateway:
    """In-memory MessageGateway. ``fail_with`` is raised once per queued error."""

    def __init__(self):
        self.prompts: list[tuple[int, str]] = []
        self.channel_posts: list[tuple[int, str]] = []
        self.errors: list[Exception] = []

    def _maybe_fail(self):
        if self.errors:
            raise self.errors.pop(0)

    def send_daily_prompt(self, discord_user_id, message):
        self._maybe_fail()
        self.prompts.append((discord_user_id, message.action_id))
        return f"m{len(self.prompts)}"

    def send_to_channel(self, channel_id, content):
        self._maybe_fail()
        self.channel_posts.append((channel_id, content))
        return f"c{len(self.channel_posts)}"


@pytest.fixture
def gateway():
    return FakeGateway()


@pytest.fixture(autouse=True)
def _simple_staticfiles(settings):
    """Avoid requiring collectstatic before running tests."""
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.fixture(autouse=True)
def _eager_celery():
    from config.celery import app

    app.conf.task_always_eager = True
    app.conf.task_eager_propagates = True
    yield
    app.conf.task_always_eager = False


@pytest.fixture(autouse=True)
def use_gateway(monkeypatch, gateway):
    """Every task in tests talks to the fake gateway, never to Discord."""
    monkeypatch.setattr("apps.dailys.tasks.get_gateway", lambda: gateway)
    monkeypatch.setattr(
        "apps.notifications.management.commands.reprocess_deliveries.get_gateway", lambda: gateway
    )
    return gateway


@pytest.fixture(autouse=True)
def _clean_bus():
    from apps.dailys import listeners

    bus.clear()
    listeners.register()
    yield
    bus.clear()


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)


@pytest.fixture
def make_member(db):
    counter = iter(range(1, 1000))

    def make(role=MemberRole.DEVELOPER, discord_id="auto", active=True, name=None):
        n = next(counter)
        user = User.objects.create_user(username=f"user{n}")
        return MemberProfile.objects.create(
            user=user,
            display_name=name or f"Member {n}",
            role=role,
            discord_user_id=1000 + n if discord_id == "auto" else discord_id,
            is_active=active,
        )

    return make


__all__ = ["FakeGateway", "PermanentError", "TransientError"]
