from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user model. Discord identity lives on MemberProfile, never as the PK."""


class MemberRole(models.TextChoices):
    CEO = "CEO", "CEO"
    TECH_LEAD = "TECH_LEAD", "Tech Lead"
    DEVELOPER = "DEVELOPER", "Developer"
    ADMIN = "ADMIN", "Admin"


class MemberProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="member")
    discord_user_id = models.BigIntegerField(unique=True, null=True, blank=True)
    display_name = models.CharField(max_length=150)
    role = models.CharField(max_length=20, choices=MemberRole.choices, default=MemberRole.DEVELOPER)
    is_active = models.BooleanField(default=True)
    timezone = models.CharField(
        max_length=64, blank=True, help_text="IANA name; empty uses the organization timezone."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_name"]

    def __str__(self) -> str:
        return self.display_name
