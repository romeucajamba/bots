from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    DJANGO_CSRF_TRUSTED_ORIGINS=(list, []),
    DJANGO_USE_HTTPS=(bool, False),
    DJANGO_SECURE_SSL_REDIRECT=(bool, False),
    DJANGO_DB_CONN_MAX_AGE=(str, "0"),
    ORGANIZATION_TIMEZONE=(str, "Africa/Luanda"),
    DISCORD_BOT_TOKEN=(str, ""),
    DISCORD_GUILD_ID=(str, ""),
    DISCORD_REPORTS_CHANNEL_ID=(str, ""),
    DISCORD_ANNOUNCEMENTS_CHANNEL_ID=(str, ""),
    DAILY_SEND_TIME=(str, "09:00"),
    DAILY_MAX_REMINDERS=(str, "2"),
    CELERY_BROKER_URL=(str, "redis://localhost:6379/0"),
)
_env_file = BASE_DIR / ".env"
if _env_file.is_file():
    environ.Env.read_env(_env_file)


def _optional_int(value: str, default: int = 0) -> int:
    """Blank env values (common in PaaS/Coolify and .env.example) fall back to default."""
    cleaned = str(value).strip()
    return int(cleaned) if cleaned else default


def _str_or_default(value: str, default: str) -> str:
    cleaned = str(value).strip()
    return cleaned if cleaned else default


SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS") or ["localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [origin for origin in env("DJANGO_CSRF_TRUSTED_ORIGINS") if origin.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.core",
    "apps.accounts",
    "apps.dailys",
    "apps.notifications",
    "apps.integrations",
    "apps.audit",
    "apps.organization",
    "apps.dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = _optional_int(env("DJANGO_DB_CONN_MAX_AGE"), 0)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-pt"
USE_I18N = True
USE_TZ = True
# Server clock stays UTC; the organization timezone is explicit and separate.
TIME_ZONE = "UTC"
ORGANIZATION_TIMEZONE = _str_or_default(env("ORGANIZATION_TIMEZONE"), "Africa/Luanda")

LOGIN_URL = "dashboard:login"
LOGIN_REDIRECT_URL = "dashboard:overview"
LOGOUT_REDIRECT_URL = "dashboard:login"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
WHITENOISE_MANIFEST_STRICT = False

# Security hardening (HTTPS headers/cookies enabled explicitly via DJANGO_USE_HTTPS in production).
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

if env("DJANGO_USE_HTTPS"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_SSL_REDIRECT = env("DJANGO_SECURE_SSL_REDIRECT")
    SECURE_REDIRECT_EXEMPT = [r"^health/$"]

# Discord (all IDs come from configuration; never hard-coded).
DISCORD_BOT_TOKEN = env("DISCORD_BOT_TOKEN")
DISCORD_GUILD_ID = _optional_int(env("DISCORD_GUILD_ID"))
DISCORD_REPORTS_CHANNEL_ID = _optional_int(env("DISCORD_REPORTS_CHANNEL_ID"))
DISCORD_ANNOUNCEMENTS_CHANNEL_ID = _optional_int(env("DISCORD_ANNOUNCEMENTS_CHANNEL_ID"))

# Daily defaults; can be overridden by DailyConfig in the database.
DAILY_SEND_TIME = _str_or_default(env("DAILY_SEND_TIME"), "09:00")
DAILY_MAX_REMINDERS = _optional_int(env("DAILY_MAX_REMINDERS"), 2)

# Celery: broker holds queued work; PostgreSQL stays the source of truth.
CELERY_BROKER_URL = _str_or_default(env("CELERY_BROKER_URL"), "redis://localhost:6379/0")
CELERY_TIMEZONE = "UTC"
CELERY_TASK_ACKS_LATE = True  # re-deliver if a worker dies mid-task; tasks are idempotent
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_SOFT_TIME_LIMIT = 60
CELERY_TASK_TIME_LIMIT = 90
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BEAT_SCHEDULE = {
    "daily-tick": {"task": "apps.dailys.tasks.tick", "schedule": 60.0},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
