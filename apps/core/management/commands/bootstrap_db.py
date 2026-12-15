"""Safe, idempotent startup bootstrap: wait for DB, lock, migrate, ensure superuser.

Designed to run automatically on container startup (before Gunicorn) without
dropping tables, overwriting data, or racing across concurrent replicas.
"""

import os
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, connection

ADVISORY_LOCK_ID = 734291845


class Command(BaseCommand):
    help = "Wait for DB, acquire advisory lock, run pending migrations, and ensure superuser."

    def add_arguments(self, parser):
        parser.add_argument(
            "--timeout",
            type=int,
            default=int((os.environ.get("DB_WAIT_TIMEOUT") or "").strip() or "30"),
            help="Seconds to wait for the database to become reachable (default: 30).",
        )

    def _wait_for_db(self, timeout: int) -> None:
        deadline = time.monotonic() + max(timeout, 1)
        attempt = 0
        while True:
            attempt += 1
            try:
                connection.ensure_connection()
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
                return
            except OperationalError as exc:
                connection.close()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise CommandError(
                        f"Database unreachable after {timeout}s ({attempt} attempts): {exc}"
                    ) from exc
                sleep_for = min(1.0 * attempt, 3.0, remaining)
                self.stdout.write(
                    f"bootstrap_db: waiting for database "
                    f"(attempt {attempt}, retry in {sleep_for:.1f}s)..."
                )
                time.sleep(sleep_for)

    def _run_locked(self) -> None:
        is_pg = connection.vendor == "postgresql"
        if is_pg:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_lock(%s)", [ADVISORY_LOCK_ID])
        try:
            call_command("migrate", interactive=False, stdout=self.stdout, stderr=self.stderr)
            call_command("ensure_superuser", stdout=self.stdout, stderr=self.stderr)
        finally:
            if is_pg:
                try:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT pg_advisory_unlock(%s)", [ADVISORY_LOCK_ID])
                except OperationalError:
                    pass

    def handle(self, *args, **options):
        self._wait_for_db(timeout=options["timeout"])
        self._run_locked()
