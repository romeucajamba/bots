from datetime import date

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from apps.accounts.permissions import Capability, capabilities_for, member_for
from apps.core.time import work_date as today_in_org

from . import queries


def _selected_date(request) -> date:
    raw = request.GET.get("date", "")
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return today_in_org()


def _context(request, active: str, **extra) -> dict:
    return {
        "active": active,
        "caps": {c.value: True for c in capabilities_for(request.user)},
        "member": member_for(request.user),
        **extra,
    }


@login_required
def overview(request):
    caps = capabilities_for(request.user)
    if not caps:
        raise PermissionDenied
    day = _selected_date(request)
    summary = queries.day_summary(day) if Capability.VIEW_SUMMARY in caps else None
    failures = queries.failed_deliveries(day) if Capability.VIEW_DELIVERY_STATUS in caps else None
    return render(
        request,
        "dashboard/overview.html",
        _context(request, "overview", day=day, summary=summary, failures=failures),
    )


@login_required
def dailys(request):
    caps = capabilities_for(request.user)
    day = _selected_date(request)
    if Capability.VIEW_TEAM_DAILYS in caps:
        reports = queries.dailys_for(day)
        scope = "team"
    elif Capability.VIEW_OWN_DAILYS in caps:
        reports = queries.dailys_for(day, member=member_for(request.user))
        scope = "own"
    else:
        raise PermissionDenied
    return render(
        request,
        "dashboard/dailys.html",
        _context(request, "dailys", day=day, reports=reports, scope=scope),
    )
