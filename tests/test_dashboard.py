from datetime import date

import pytest
from django.contrib.auth.models import AnonymousUser
from django.urls import reverse

from apps.accounts.models import MemberRole, User
from apps.accounts.permissions import Capability, capabilities_for
from apps.core.time import work_date
from apps.dailys.models import DailyReport, DailyStatus
from apps.dailys.services import DailyInput, submit_daily
from apps.notifications.models import DeliveryStatus, NotificationDelivery, NotificationKind

DAY = date(2026, 3, 2)
URL = {"overview": reverse("dashboard:overview"), "dailys": reverse("dashboard:dailys")}


@pytest.fixture
def login(client):
    def do(member):
        client.force_login(member.user)
        return client

    return do


def test_anonymous_is_redirected_to_login(client, db):
    for url in URL.values():
        response = client.get(url)
        assert response.status_code == 302
        assert response.url.startswith(reverse("dashboard:login"))


def test_login_page_renders(client, db):
    assert client.get(reverse("dashboard:login")).status_code == 200


def test_anonymous_has_no_capabilities():
    assert capabilities_for(AnonymousUser()) == frozenset()


def test_ceo_capabilities_exclude_individual_detail(make_member):
    caps = capabilities_for(make_member(role=MemberRole.CEO).user)
    assert Capability.VIEW_SUMMARY in caps
    private = {
        Capability.VIEW_OWN_DAILYS,
        Capability.VIEW_TEAM_DAILYS,
        Capability.VIEW_MEMBERS,
        Capability.MANAGE_MEMBERS,
        Capability.VIEW_DELIVERY_STATUS,
    }
    assert not caps & private


def test_developer_sees_only_own_dailys(make_member, login):
    me, other = make_member(name="Me"), make_member(name="Other")
    submit_daily(me, DAY, DailyInput("my work"))
    submit_daily(other, DAY, DailyInput("secret work"))
    body = login(me).get(URL["dailys"], {"date": DAY.isoformat()}).content.decode()
    assert "my work" in body
    assert "secret work" not in body


def test_tech_lead_sees_team_dailys(make_member, login):
    lead, dev = make_member(role=MemberRole.TECH_LEAD), make_member()
    submit_daily(dev, DAY, DailyInput("team work"))
    body = login(lead).get(URL["dailys"], {"date": DAY.isoformat()}).content.decode()
    assert "team work" in body


def test_ceo_gets_summary_but_no_individual_detail(make_member, login):
    ceo, dev = make_member(role=MemberRole.CEO), make_member()
    submit_daily(dev, DAY, DailyInput("private detail"))
    client = login(ceo)
    overview = client.get(URL["overview"], {"date": DAY.isoformat()})
    assert overview.status_code == 200
    assert overview.context["summary"].submitted == 1
    assert client.get(URL["dailys"]).status_code == 403


def test_user_without_member_profile_is_forbidden(client, db):
    client.force_login(User.objects.create_user(username="ghost"))
    assert client.get(URL["overview"]).status_code == 403


def test_superuser_acts_as_admin(client, db):
    client.force_login(User.objects.create_superuser(username="root", password="x"))
    assert client.get(URL["overview"]).status_code == 200
    assert client.get(URL["dailys"]).status_code == 200


def test_summary_counts_awaiting_without_judging(make_member, login):
    lead = make_member(role=MemberRole.TECH_LEAD)
    a, b = make_member(), make_member()
    make_member(active=False)
    report = submit_daily(a, DAY, DailyInput("x", blocker_status="BLOCKED"))
    DailyReport.objects.filter(pk=report.pk).update(status=DailyStatus.REVIEWED)
    summary = login(lead).get(URL["overview"], {"date": DAY.isoformat()}).context["summary"]
    assert (summary.eligible, summary.submitted, summary.awaiting, summary.blocked) == (3, 1, 2, 1)
    assert b.pk  # b is awaiting, not "missing"


def test_delivery_failures_visible_to_leads_only(make_member, login):
    lead, dev = make_member(role=MemberRole.TECH_LEAD), make_member()
    NotificationDelivery.objects.create(
        kind=NotificationKind.DAILY_PROMPT,
        recipient=dev,
        business_date=DAY,
        status=DeliveryStatus.FAILED,
        last_error_code="dm_closed",
    )
    assert (
        login(lead).get(URL["overview"], {"date": DAY.isoformat()}).context["failures"].count() == 1
    )
    assert login(dev).get(URL["overview"], {"date": DAY.isoformat()}).context["failures"] is None


def test_user_text_is_escaped(make_member, login):
    dev = make_member()
    submit_daily(dev, DAY, DailyInput("<script>alert(1)</script>"))
    body = login(dev).get(URL["dailys"], {"date": DAY.isoformat()}).content.decode()
    assert "<script>alert(1)</script>" not in body
    assert "&lt;script&gt;" in body


def test_bad_date_falls_back_to_today(make_member, login):
    response = login(make_member()).get(URL["dailys"], {"date": "not-a-date"})
    assert response.status_code == 200
    assert response.context["day"] == work_date()
