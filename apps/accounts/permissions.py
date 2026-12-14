"""Central authorization. Role -> capabilities is data, so policy changes touch one table.

Never rely on Discord roles or on hidden UI: every view asks this module.
"""

from enum import StrEnum

from .models import MemberProfile, MemberRole


class Capability(StrEnum):
    VIEW_OWN_DAILYS = "view_own_dailys"
    VIEW_TEAM_DAILYS = "view_team_dailys"
    VIEW_SUMMARY = "view_summary"  # aggregate counts only, no individual detail
    VIEW_DELIVERY_STATUS = "view_delivery_status"
    VIEW_ORGANIZATION = "view_organization"  # teams and projects, read-only
    VIEW_MEMBERS = "view_members"
    MANAGE_MEMBERS = "manage_members"
    MANAGE_TEAMS = "manage_teams"
    MANAGE_PROJECTS = "manage_projects"
    MANAGE_SETTINGS = "manage_settings"
    VIEW_AUDIT = "view_audit"


_BASE = {Capability.VIEW_ORGANIZATION}
_LEAD = _BASE | {
    Capability.VIEW_OWN_DAILYS,
    Capability.VIEW_TEAM_DAILYS,
    Capability.VIEW_SUMMARY,
    Capability.VIEW_DELIVERY_STATUS,
    Capability.VIEW_MEMBERS,
    Capability.MANAGE_TEAMS,
    Capability.MANAGE_PROJECTS,
}

# Provisional policy (SECURITY.md §2): confirm with the organization.
ROLE_CAPABILITIES: dict[str, frozenset[Capability]] = {
    MemberRole.DEVELOPER: frozenset(_BASE | {Capability.VIEW_OWN_DAILYS}),
    MemberRole.TECH_LEAD: frozenset(_LEAD),
    MemberRole.ADMIN: frozenset(
        _LEAD | {Capability.MANAGE_MEMBERS, Capability.MANAGE_SETTINGS, Capability.VIEW_AUDIT}
    ),
    # The CEO sees aggregates, not private individual detail, by default.
    MemberRole.CEO: frozenset(_BASE | {Capability.VIEW_SUMMARY}),
}


def member_for(user) -> MemberProfile | None:
    if not getattr(user, "is_authenticated", False):
        return None
    return MemberProfile.objects.filter(user=user, is_active=True).first()


def capabilities_for(user) -> frozenset[Capability]:
    if not getattr(user, "is_authenticated", False):
        return frozenset()
    if user.is_superuser:
        return ROLE_CAPABILITIES[MemberRole.ADMIN]
    member = member_for(user)
    return ROLE_CAPABILITIES.get(member.role, frozenset()) if member else frozenset()


def has_capability(user, capability: Capability) -> bool:
    return capability in capabilities_for(user)
