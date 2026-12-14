from datetime import time

from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction

from apps.accounts.models import MemberProfile, MemberRole
from apps.dailys.models import DailyConfig
from apps.organization.models import Project, Team

User = get_user_model()


class StyledForm:
    """Marks widgets so the Discord stylesheet can style them."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "check"
            elif isinstance(widget, forms.CheckboxSelectMultiple):
                widget.attrs["class"] = "checklist"
            else:
                widget.attrs["class"] = "input"


class MemberForm(StyledForm, forms.ModelForm):
    """Creates/edits a member and the login user behind it."""

    username = forms.CharField(max_length=150, label="Utilizador")
    email = forms.EmailField(required=False, label="E-mail")
    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False),
        label="Palavra-passe inicial",
        help_text=(
            "Opcional. Sem palavra-passe o membro só interage pelo Discord. "
            "Se o utilizador já existir sem ser membro, é ligado e a palavra-passe mantém-se."
        ),
    )

    class Meta:
        model = MemberProfile
        fields = ["display_name", "role", "discord_user_id", "timezone", "is_active"]
        labels = {
            "display_name": "Nome",
            "role": "Papel",
            "discord_user_id": "Discord user ID",
            "timezone": "Fuso horário (opcional)",
            "is_active": "Ativo",
        }
        help_texts = {
            "discord_user_id": "Modo programador no Discord > clicar no utilizador > Copiar ID.",
            "timezone": "Nome IANA, ex.: Africa/Luanda. Vazio usa o fuso da organização.",
        }

    field_order = [
        "display_name",
        "username",
        "email",
        "password",
        "role",
        "discord_user_id",
        "timezone",
        "is_active",
    ]

    def __init__(self, *args, acting_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.acting_user = acting_user
        if self.instance.pk:
            user = self.instance.user
            self.fields["username"].initial = user.username
            self.fields["email"].initial = user.email
            self.fields["password"].help_text = "Deixar vazio mantém a palavra-passe atual."
            self.fields["password"].label = "Nova palavra-passe"
            # Nobody can lock themselves out by demoting or deactivating their own account.
            if acting_user is not None and user.pk == acting_user.pk:
                for name in ("role", "is_active"):
                    self.fields[name].disabled = True
                    self.fields[name].help_text = "Não podes alterar o teu próprio acesso."
        self.fields["discord_user_id"].required = False

    linked_existing_user = False

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        qs = User.objects.filter(username__iexact=username)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.user_id)
        existing = qs.first()
        if existing is None:
            return username
        if MemberProfile.objects.filter(user=existing).exists():
            raise forms.ValidationError("Este utilizador já é membro.")
        # A login user without a member profile (e.g. the first superuser): link it.
        self._existing_user = existing
        self.linked_existing_user = True
        return existing.username

    def clean_timezone(self):
        tz = self.cleaned_data["timezone"].strip()
        if tz:
            from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

            try:
                ZoneInfo(tz)
            except (ZoneInfoNotFoundError, ValueError):
                raise forms.ValidationError("Fuso horário inválido.") from None
        return tz

    def clean_discord_user_id(self):
        value = self.cleaned_data["discord_user_id"]
        if value is not None and value <= 0:
            raise forms.ValidationError("ID inválido.")
        return value

    @transaction.atomic
    def save(self, commit=True):
        data = self.cleaned_data
        if self.instance.pk:
            user = self.instance.user
        elif self.linked_existing_user:
            user = self._existing_user
        else:
            user = User()
        user.username = data["username"]
        if data["email"] or not user.pk:
            user.email = data["email"]  # linking never blanks an existing e-mail
        if data["password"]:
            user.set_password(data["password"])
        elif not user.pk:
            user.set_unusable_password()  # linked users keep their current password
        user.save()
        member = super().save(commit=False)
        member.user = user
        member.save()
        return member


class TeamForm(StyledForm, forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name", "description", "lead", "members", "is_active"]
        labels = {
            "name": "Nome",
            "description": "Descrição",
            "lead": "Líder",
            "members": "Membros",
            "is_active": "Ativa",
        }
        widgets = {
            "members": forms.CheckboxSelectMultiple,
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        active = MemberProfile.objects.filter(is_active=True)
        self.fields["lead"].queryset = active
        self.fields["members"].queryset = active
        self.fields["lead"].required = False

    def clean(self):
        cleaned = super().clean()
        lead, members = cleaned.get("lead"), cleaned.get("members")
        if lead and members is not None and lead not in members:
            cleaned["members"] = members | MemberProfile.objects.filter(pk=lead.pk)
        return cleaned


class ProjectForm(StyledForm, forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name", "description", "status", "team"]
        labels = {"name": "Nome", "description": "Descrição", "status": "Estado", "team": "Equipa"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team"].queryset = Team.objects.filter(is_active=True)
        self.fields["team"].required = False


class DailySettingsForm(StyledForm, forms.ModelForm):
    eligible_roles = forms.MultipleChoiceField(
        choices=MemberRole.choices,
        widget=forms.CheckboxSelectMultiple,
        label="Papéis que recebem o daily",
    )
    send_time = forms.TimeField(
        widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
        label="Hora de envio",
        initial=time(9, 0),
    )

    class Meta:
        model = DailyConfig
        fields = [
            "enabled",
            "send_time",
            "timezone",
            "max_reminders",
            "reminder_interval_minutes",
            "reports_channel_id",
            "eligible_roles",
        ]
        labels = {
            "enabled": "Daily ativo",
            "timezone": "Fuso horário (opcional)",
            "max_reminders": "Máximo de lembretes",
            "reminder_interval_minutes": "Minutos entre lembretes",
            "reports_channel_id": "ID do canal de relatórios",
        }
        help_texts = {"timezone": "Vazio usa o fuso da organização."}

    def clean_timezone(self):
        return MemberForm.clean_timezone(self)

    def clean_reminder_interval_minutes(self):
        value = self.cleaned_data["reminder_interval_minutes"]
        if value < 1:
            raise forms.ValidationError("Mínimo 1 minuto.")
        return value
