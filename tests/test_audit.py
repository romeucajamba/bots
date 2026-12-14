from django.contrib.auth.models import AnonymousUser

from apps.audit.models import AuditEvent
from apps.audit.services import record


def test_record_drops_sensitive_keys(make_member):
    member = make_member()
    event = record(member.user, "x.done", member, password="p", Token="t", note="ok")
    assert event.metadata == {"note": "ok"}
    assert event.object_type == "MemberProfile" and event.object_id == str(member.pk)


def test_system_actions_have_no_actor(make_member):
    member = make_member()
    assert record(AnonymousUser(), "system.tick", member).actor is None
    assert AuditEvent.objects.count() == 1
