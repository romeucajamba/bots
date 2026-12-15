#!/bin/sh
set -eu

# Run safe, incremental DB migrations (+ optional idempotent superuser bootstrap)
# automatically when starting the web server / full stack, or whenever AUTO_MIGRATE=true.
# Set AUTO_MIGRATE=false to skip migrations on startup (e.g. if CI/CD runs them separately).
should_migrate="${AUTO_MIGRATE:-auto}"
if [ "$should_migrate" = "auto" ]; then
    case "${1:-}:${2:-}" in
        gunicorn:*|*:*/docker-run-stack.py|*/docker-run-stack.py:*)
            should_migrate="true"
            ;;
        *)
            should_migrate="false"
            ;;
    esac
fi

if [ "$should_migrate" = "true" ]; then
    python manage.py bootstrap_db
fi

exec "$@"
