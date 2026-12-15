# syntax=docker/dockerfile:1.7

# ==============================================================================
# Stage 1: Builder (installs production deps with uv + builds static assets)
# ==============================================================================
ARG PYTHON_VERSION=3.13
FROM python:${PYTHON_VERSION}-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.9.30 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_NO_DEV=1

WORKDIR /app

# 1. Install only locked production dependencies first (optimal layer cache).
#    Uses bind mounts so pyproject.toml/uv.lock and cache never bloat layers.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project --no-dev \
 && chmod -R a+rX,go-w /app/.venv

# 2. Copy only runtime application code (defense in depth alongside .dockerignore).
COPY manage.py ./
COPY config/ ./config/
COPY apps/ ./apps/

# 3. Pre-compile application bytecode and collect compressed static files.
#    Dummy env vars are scoped strictly to this RUN command and never persist in ENV/layers.
RUN /app/.venv/bin/python -m compileall -q config apps manage.py \
 && DJANGO_SECRET_KEY="build-only-collectstatic-placeholder" \
    DATABASE_URL="sqlite:///:memory:" \
    /app/.venv/bin/python manage.py collectstatic --noinput --clear \
 && chmod -R a+rX,go-w /app/config /app/apps /app/manage.py /app/staticfiles

# ==============================================================================
# Stage 2: Runtime (minimal, patched, non-root, immutable application tree)
# ==============================================================================
FROM python:${PYTHON_VERSION}-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="Company Ops" \
      org.opencontainers.image.description="Django modular monolith + Discord bot + Celery workers for internal team ops." \
      org.opencontainers.image.vendor="Gcorporate"

# Patch base OS packages, install minimal runtime dependencies only
# (tini for PID 1 signal handling, tzdata for ZoneInfo("Africa/Luanda"), ca-certificates for TLS),
# and remove system pip/ensurepip to eliminate unnecessary scanner CVEs.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends \
        ca-certificates \
        tini \
        tzdata \
 && apt-get purge -y --auto-remove \
 && rm -rf /var/lib/apt/lists/* \
           /tmp/* \
           /var/tmp/* \
           /usr/local/bin/pip* \
           /usr/local/lib/python*/ensurepip \
           /usr/local/lib/python*/site-packages/pip*

# Create dedicated unprivileged user/group (numeric UID/GID for K8s runAsNonRoot).
RUN groupadd --gid 10001 app \
 && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin app

ENV PATH="/app/.venv/bin:$PATH" \
    VIRTUAL_ENV="/app/.venv" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    DJANGO_SETTINGS_MODULE="config.settings" \
    DJANGO_DEBUG="False" \
    TZ="UTC"

WORKDIR /app

# Copy built virtualenv, application code, and collected staticfiles owned by root:root
# (readable/executable by UID 10001, non-writable at runtime for defense in depth).
COPY --from=builder --chown=root:root /app/.venv /app/.venv
COPY --from=builder --chown=root:root /app/staticfiles /app/staticfiles
COPY --from=builder --chown=root:root /app/config /app/config
COPY --from=builder --chown=root:root /app/apps /app/apps
COPY --from=builder --chown=root:root /app/manage.py /app/manage.py
COPY --chown=root:root --chmod=0755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000

USER 10001:10001

STOPSIGNAL SIGTERM

# Pure-Python healthcheck against Django's /health/ (no curl/wget needed in image).
# Sends a valid Host header derived from DJANGO_ALLOWED_HOSTS so strict production
# ALLOWED_HOSTS (without 127.0.0.1) still passes health checks cleanly.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import os, sys, urllib.request; h = os.environ.get('DJANGO_ALLOWED_HOSTS', '127.0.0.1').split(',')[0].strip().lstrip('.'); host = '127.0.0.1' if not h or h == '*' else h; req = urllib.request.Request('http://127.0.0.1:8000/health/', headers={'Host': host}); sys.exit(0 if urllib.request.urlopen(req, timeout=3).status == 200 else 1)"]

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/docker-entrypoint.sh"]

# Default process: production Gunicorn WSGI server (override CMD for bot, worker, beat, migrate).
# Tune workers/threads at runtime via GUNICORN_CMD_ARGS without rebuilding the image.
CMD ["gunicorn", "config.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--worker-class", "gthread", \
     "--workers", "2", \
     "--threads", "4", \
     "--worker-tmp-dir", "/dev/shm", \
     "--no-control-socket", \
     "--timeout", "30", \
     "--graceful-timeout", "30", \
     "--keep-alive", "5", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "100", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
