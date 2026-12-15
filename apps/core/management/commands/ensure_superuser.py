"""Idempotent superuser bootstrap from environment variables for non-interactive deploys.

Reads DJANGO_SUPERUSER_USERNAME, DJANGO_SUPERUSER_EMAIL (optional), and
DJANGO_SUPERUSER_PASSWORD. Does nothing if unset or if the user already exists,
and never prints or logs the password.
"""

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import IntegrityError, transaction


class Command(BaseCommand):
    help = "Idempotently create the initial superuser from DJANGO_SUPERUSER_* env vars."

    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")

        if not username or not password:
            self.stdout.write(
                "ensure_superuser: skipped "
                "(DJANGO_SUPERUSER_USERNAME or DJANGO_SUPERUSER_PASSWORD not set)."
            )
            return

        user_model = get_user_model()
        if user_model.objects.filter(username=username).exists():
            self.stdout.write(f"ensure_superuser: user '{username}' already exists; skipped.")
            return

        try:
            with transaction.atomic():
                user_model.objects.create_superuser(
                    username=username,
                    email=email,
                    password=password,
                )
        except IntegrityError:
            self.stdout.write(f"ensure_superuser: user '{username}' already exists; skipped.")
            return

        self.stdout.write(f"ensure_superuser: created superuser '{username}'.")
