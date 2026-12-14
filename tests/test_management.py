import pytest
from django.urls import reverse

from apps.accounts.models import MemberProfile, MemberRole, User
from apps.audit.models import AuditEvent
from apps.dailys.models import DailyConfig
from apps.organization.models import Project, Team


@pytest.fixture
def admin(make_member):
    return make_member(role=MemberRole.ADMIN, name="Admin")


@pytest.fixture
def as_user(client):
    def do(member):
        client.force_login(member.user)
        return client

    return do


def member_payload(**over):
    data = {
        "display_name": "Ana Silva",
        "username": "ana",
        "email": "ana@example.com",
        "password": "",
        "role": MemberRole.DEVELOPER,
        "discord_user_id": "123456789012345678",
        "timezone": "",
        "is_active": "on",
    }
    data.update(over)
    return data


NEW_MEMBER = reverse("dashboard:member_new")


def test_admin_creates_member_with_login_user_and_audit(admin, as_user):
    response = as_user(admin).post(NEW_MEMBER, member_payload())
    assert response.status_code == 302
    member = MemberProfile.objects.get(display_name="Ana Silva")
    assert member.discord_user_id == 123456789012345678
    assert member.user.username == "ana"
    assert not member.user.has_usable_password()  # no password given: Discord-only member
    event = AuditEvent.objects.get(action="member.created")
    assert event.actor == admin.user and event.object_id == str(member.pk)


def test_initial_password_is_hashed_and_never_audited(admin, as_user):
    as_user(admin).post(NEW_MEMBER, member_payload(password="s3cret-pass-123"))
    user = User.objects.get(username="ana")
    assert user.check_password("s3cret-pass-123")
    assert "s3cret" not in str(list(AuditEvent.objects.values()))


def test_edit_records_old_and_new_values(admin, as_user, make_member):
    target = make_member(name="Bob", discord_id=None)
    url = reverse("dashboard:member_edit", args=[target.pk])
    payload = member_payload(
        display_name="Bob", username=target.user.username, discord_user_id="555"
    )
    as_user(admin).post(url, payload)
    target.refresh_from_db()
    assert target.discord_user_id == 555
    event = AuditEvent.objects.get(action="member.updated")
    assert event.metadata["changes"]["discord_user_id"] == {"from": None, "to": 555}


def test_unchanged_edit_writes_no_audit_event(admin, as_user, make_member):
    target = make_member(name="Bob")
    payload = member_payload(
        display_name="Bob",
        username=target.user.username,
        email="",
        discord_user_id=str(target.discord_user_id),
    )
    as_user(admin).post(reverse("dashboard:member_edit", args=[target.pk]), payload)
    assert not AuditEvent.objects.filter(action="member.updated").exists()


def test_duplicate_discord_id_and_username_are_rejected(admin, as_user, make_member):
    existing = make_member(discord_id=999)
    client = as_user(admin)
    r1 = client.post(NEW_MEMBER, member_payload(discord_user_id="999"))
    r2 = client.post(NEW_MEMBER, member_payload(username=existing.user.username))
    assert r1.status_code == 200 and "discord_user_id" in r1.context["form"].errors
    assert r2.status_code == 200 and "username" in r2.context["form"].errors
    assert not MemberProfile.objects.filter(display_name="Ana Silva").exists()


def test_invalid_timezone_is_rejected(admin, as_user):
    response = as_user(admin).post(NEW_MEMBER, member_payload(timezone="Mars/Olympus"))
    assert "timezone" in response.context["form"].errors


def test_admin_cannot_demote_or_deactivate_self(admin, as_user):
    url = reverse("dashboard:member_edit", args=[admin.pk])
    payload = member_payload(
        display_name="Admin", username=admin.user.username, role=MemberRole.DEVELOPER
    )
    payload.pop("is_active")  # unchecked
    as_user(admin).post(url, payload)
    admin.refresh_from_db()
    assert admin.role == MemberRole.ADMIN and admin.is_active


@pytest.mark.parametrize("role", [MemberRole.DEVELOPER, MemberRole.CEO, MemberRole.TECH_LEAD])
def test_only_admin_manages_members(make_member, as_user, role):
    user = make_member(role=role)
    client = as_user(user)
    assert client.get(NEW_MEMBER).status_code == 403
    assert client.post(NEW_MEMBER, member_payload()).status_code == 403
    assert not MemberProfile.objects.filter(display_name="Ana Silva").exists()


def test_member_list_visibility(make_member, as_user):
    assert (
        as_user(make_member(role=MemberRole.TECH_LEAD))
        .get(reverse("dashboard:members"))
        .status_code
        == 200
    )
    assert (
        as_user(make_member(role=MemberRole.DEVELOPER))
        .get(reverse("dashboard:members"))
        .status_code
        == 403
    )


def test_anonymous_cannot_reach_management(client, db):
    for name in ["members", "teams", "projects", "settings", "member_new"]:
        assert client.get(reverse(f"dashboard:{name}")).status_code == 302


def test_team_lead_is_added_to_members_and_audited(make_member, as_user):
    lead, dev = make_member(role=MemberRole.TECH_LEAD), make_member()
    response = as_user(lead).post(
        reverse("dashboard:team_new"),
        {
            "name": "Backend",
            "description": "",
            "lead": lead.pk,
            "members": [dev.pk],
            "is_active": "on",
        },
    )
    assert response.status_code == 302
    team = Team.objects.get(name="Backend")
    assert set(team.members.all()) == {lead, dev}
    assert AuditEvent.objects.filter(action="team.created", object_id=str(team.pk)).exists()


def test_developer_sees_teams_but_cannot_create(make_member, as_user):
    client = as_user(make_member())
    assert client.get(reverse("dashboard:teams")).status_code == 200
    assert client.get(reverse("dashboard:team_new")).status_code == 403
    assert client.get(reverse("dashboard:projects")).status_code == 200
    assert client.get(reverse("dashboard:project_new")).status_code == 403


def test_inactive_members_cannot_be_team_members(make_member, as_user):
    lead, gone = make_member(role=MemberRole.TECH_LEAD), make_member(active=False)
    response = as_user(lead).post(
        reverse("dashboard:team_new"),
        {"name": "X", "description": "", "members": [gone.pk], "is_active": "on"},
    )
    assert response.status_code == 200 and "members" in response.context["form"].errors


def test_project_create_and_archive(make_member, as_user):
    lead = make_member(role=MemberRole.TECH_LEAD)
    team = Team.objects.create(name="Core")
    client = as_user(lead)
    client.post(
        reverse("dashboard:project_new"),
        {"name": "Portal", "description": "d", "status": "ACTIVE", "team": team.pk},
    )
    project = Project.objects.get(name="Portal")
    assert project.team == team
    client.post(
        reverse("dashboard:project_edit", args=[project.pk]),
        {"name": "Portal", "description": "d", "status": "ARCHIVED", "team": team.pk},
    )
    project.refresh_from_db()
    assert project.status == "ARCHIVED"
    assert AuditEvent.objects.get(action="project.updated").metadata["changes"]["status"] == {
        "from": "ACTIVE",
        "to": "ARCHIVED",
    }


def test_only_admin_edits_daily_settings(admin, make_member, as_user):
    url = reverse("dashboard:settings")
    assert as_user(make_member(role=MemberRole.TECH_LEAD)).get(url).status_code == 403
    payload = {
        "enabled": "on",
        "send_time": "08:30",
        "timezone": "",
        "max_reminders": 3,
        "reminder_interval_minutes": 90,
        "reports_channel_id": "42",
        "eligible_roles": [MemberRole.DEVELOPER],
    }
    response = as_user(admin).post(url, payload)
    assert response.status_code == 302
    cfg = DailyConfig.load()
    assert (cfg.send_time.hour, cfg.send_time.minute, cfg.max_reminders) == (8, 30, 3)
    assert cfg.eligible_roles == [MemberRole.DEVELOPER]
    assert AuditEvent.objects.filter(action="daily_config.updated").exists()


def test_settings_reject_zero_interval(admin, as_user):
    payload = {
        "enabled": "on",
        "send_time": "08:30",
        "timezone": "",
        "max_reminders": 1,
        "reminder_interval_minutes": 0,
        "eligible_roles": [MemberRole.DEVELOPER],
    }
    response = as_user(admin).post(reverse("dashboard:settings"), payload)
    assert "reminder_interval_minutes" in response.context["form"].errors


def test_existing_user_without_member_is_linked_not_rejected(admin, as_user):
    root = User.objects.create_superuser(username="root", password="keep-me-123", email="r@x.io")
    response = as_user(admin).post(
        NEW_MEMBER, member_payload(username="root", email="", display_name="Root")
    )
    assert response.status_code == 302
    member = MemberProfile.objects.get(display_name="Root")
    assert member.user == root
    root.refresh_from_db()
    assert root.check_password("keep-me-123")  # untouched
    assert root.email == "r@x.io"  # not blanked
    assert root.is_superuser
    assert AuditEvent.objects.get(action="member.created").metadata["linked_existing_user"]


def test_user_that_is_already_a_member_is_rejected(admin, as_user, make_member):
    taken = make_member()
    response = as_user(admin).post(NEW_MEMBER, member_payload(username=taken.user.username))
    assert "já é membro" in str(response.context["form"].errors["username"])
