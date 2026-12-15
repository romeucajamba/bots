from io import StringIO

import pytest
from django.core.management import call_command
from django.db import IntegrityError

from apps.accounts.models import MemberProfile, User


def test_discord_id_is_unique(make_member):
    make_member(discord_id=42)
    user = User.objects.create_user(username="other")
    with pytest.raises(IntegrityError):
        MemberProfile.objects.create(user=user, display_name="Dup", discord_user_id=42)


def test_discord_id_nullable_until_linked(make_member):
    make_member(discord_id=None)
    make_member(discord_id=None)
    assert MemberProfile.objects.filter(discord_user_id__isnull=True).count() == 2


def test_ensure_superuser_skips_when_env_not_set(db, monkeypatch):
    monkeypatch.delenv("DJANGO_SUPERUSER_USERNAME", raising=False)
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)
    out = StringIO()
    call_command("ensure_superuser", stdout=out)
    assert "skipped" in out.getvalue()
    assert User.objects.filter(is_superuser=True).count() == 0


def test_ensure_superuser_creates_once_and_never_leaks_password(db, monkeypatch):
    secret = "SuperSecret!Pass#2026"
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "opsadmin")
    monkeypatch.setenv("DJANGO_SUPERUSER_EMAIL", "ops@example.com")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", secret)

    out1 = StringIO()
    call_command("ensure_superuser", stdout=out1)
    assert "created superuser 'opsadmin'" in out1.getvalue()
    assert secret not in out1.getvalue()

    user = User.objects.get(username="opsadmin")
    assert user.is_superuser
    assert user.is_staff
    assert user.email == "ops@example.com"
    assert user.check_password(secret)

    # Second run with a different password must be a safe no-op.
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "AnotherPass!9999")
    out2 = StringIO()
    call_command("ensure_superuser", stdout=out2)
    assert "already exists" in out2.getvalue()
    assert "AnotherPass!9999" not in out2.getvalue()
    user.refresh_from_db()
    assert user.check_password(secret)
