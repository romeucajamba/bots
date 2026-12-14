import pytest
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
