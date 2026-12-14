"""Management screens (members, teams, projects, daily settings).

Every view declares the capability it needs; the check lives in accounts.permissions.
Nothing is hard-deleted: records are deactivated/archived to keep history.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from apps.accounts.models import MemberProfile
from apps.accounts.permissions import Capability, capabilities_for, has_capability, member_for
from apps.audit import services as audit
from apps.dailys.models import DailyConfig
from apps.organization.models import Project, Team

from .forms import DailySettingsForm, MemberForm, ProjectForm, TeamForm


def nav_context(request, active: str) -> dict:
    return {
        "active": active,
        "caps": {c.value: True for c in capabilities_for(request.user)},
        "member": member_for(request.user),
    }


class CapabilityMixin(LoginRequiredMixin):
    capability: Capability
    active = ""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not has_capability(request.user, self.capability):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(nav_context(self.request, self.active))
        return ctx


class ManageListView(CapabilityMixin, ListView):
    template_name = "dashboard/manage_list.html"
    title = ""
    new_url = ""
    new_label = ""
    manage_capability: Capability | None = None
    headers: tuple[str, ...] = ()
    edit_name = ""

    def rows(self, obj) -> list:
        raise NotImplementedError

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        can_manage = self.manage_capability and has_capability(
            self.request.user, self.manage_capability
        )
        ctx.update(
            title=self.title,
            headers=self.headers,
            rows=[(obj, self.rows(obj)) for obj in ctx["object_list"]],
            new_url=self.new_url if can_manage else "",
            new_label=self.new_label,
            edit_name=self.edit_name if can_manage else "",
        )
        return ctx


class AuditedFormMixin:
    """Saves through the form, writes an audit event, flashes a message, redirects."""

    success_url: str
    audit_prefix = ""
    label = ""

    def form_valid(self, form):
        creating = form.instance.pk is None
        diff = {} if creating else audit_changes(form)
        self.object = form.save()
        action = f"{self.audit_prefix}.{'created' if creating else 'updated'}"
        extra = (
            {"linked_existing_user": True} if getattr(form, "linked_existing_user", False) else {}
        )
        if creating or diff:
            audit.record(self.request.user, action, self.object, changes=diff, **extra)
        messages.success(self.request, f"{self.label} guardado.")
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = f"Novo: {self.label}" if self.object is None else f"Editar {self.label}"
        ctx["back_url"] = self.success_url
        return ctx


def audit_changes(form) -> dict:
    return audit.changes(form)


# ---- members ---------------------------------------------------------------


class MemberList(ManageListView):
    capability = Capability.VIEW_MEMBERS
    manage_capability = Capability.MANAGE_MEMBERS
    model = MemberProfile
    active = "members"
    title = "membros"
    headers = ("Nome", "Papel", "Discord ID", "Estado")
    new_url = reverse_lazy("dashboard:member_new")
    new_label = "Novo membro"
    edit_name = "dashboard:member_edit"

    def get_queryset(self):
        return MemberProfile.objects.select_related("user")

    def rows(self, m):
        return [
            m.display_name,
            m.get_role_display(),
            m.discord_user_id or "não ligado",
            "ativo" if m.is_active else "inativo",
        ]


class MemberFormMixin(AuditedFormMixin, CapabilityMixin):
    capability = Capability.MANAGE_MEMBERS
    model = MemberProfile
    form_class = MemberForm
    template_name = "dashboard/manage_form.html"
    success_url = reverse_lazy("dashboard:members")
    active = "members"
    audit_prefix = "member"
    label = "membro"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["acting_user"] = self.request.user
        return kwargs


class MemberCreate(MemberFormMixin, CreateView):
    pass


class MemberUpdate(MemberFormMixin, UpdateView):
    pass


# ---- teams -----------------------------------------------------------------


class TeamList(ManageListView):
    capability = Capability.VIEW_ORGANIZATION
    manage_capability = Capability.MANAGE_TEAMS
    model = Team
    active = "teams"
    title = "equipas"
    headers = ("Equipa", "Líder", "Membros", "Estado")
    new_url = reverse_lazy("dashboard:team_new")
    new_label = "Nova equipa"
    edit_name = "dashboard:team_edit"

    def get_queryset(self):
        return Team.objects.select_related("lead").prefetch_related("members")

    def rows(self, t):
        return [
            t.name,
            t.lead.display_name if t.lead else "—",
            ", ".join(m.display_name for m in t.members.all()) or "—",
            "ativa" if t.is_active else "inativa",
        ]


class TeamFormMixin(AuditedFormMixin, CapabilityMixin):
    capability = Capability.MANAGE_TEAMS
    model = Team
    form_class = TeamForm
    template_name = "dashboard/manage_form.html"
    success_url = reverse_lazy("dashboard:teams")
    active = "teams"
    audit_prefix = "team"
    label = "equipa"


class TeamCreate(TeamFormMixin, CreateView):
    pass


class TeamUpdate(TeamFormMixin, UpdateView):
    pass


# ---- projects --------------------------------------------------------------


class ProjectList(ManageListView):
    capability = Capability.VIEW_ORGANIZATION
    manage_capability = Capability.MANAGE_PROJECTS
    model = Project
    active = "projects"
    title = "projetos"
    headers = ("Projeto", "Equipa", "Estado")
    new_url = reverse_lazy("dashboard:project_new")
    new_label = "Novo projeto"
    edit_name = "dashboard:project_edit"

    def get_queryset(self):
        return Project.objects.select_related("team")

    def rows(self, p):
        return [p.name, p.team.name if p.team else "—", p.get_status_display()]


class ProjectFormMixin(AuditedFormMixin, CapabilityMixin):
    capability = Capability.MANAGE_PROJECTS
    model = Project
    form_class = ProjectForm
    template_name = "dashboard/manage_form.html"
    success_url = reverse_lazy("dashboard:projects")
    active = "projects"
    audit_prefix = "project"
    label = "projeto"


class ProjectCreate(ProjectFormMixin, CreateView):
    pass


class ProjectUpdate(ProjectFormMixin, UpdateView):
    pass


# ---- daily settings --------------------------------------------------------


class DailySettings(AuditedFormMixin, CapabilityMixin, UpdateView):
    capability = Capability.MANAGE_SETTINGS
    form_class = DailySettingsForm
    template_name = "dashboard/manage_form.html"
    success_url = reverse_lazy("dashboard:settings")
    active = "settings"
    audit_prefix = "daily_config"
    label = "definições do daily"

    def get_object(self, queryset=None):
        return DailyConfig.load()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_title"] = "Definições do daily"
        ctx["back_url"] = ""
        return ctx
