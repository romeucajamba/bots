from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    ORGANIZATION_TIMEZONE=(str, "Africa/Luanda"),
    DISCORD_BOT_TOKEN=(str, ""),
    DISCORD_GUILD_ID=(str, ""),
    DISCORD_REPORTS_CHANNEL_ID=(str, ""),
    DISCORD_ANNOUNCEMENTS_CHANNEL_ID=(str, ""),
    DAILY_SEND_TIME=(str, "09:00"),
    DAILY_MAX_REMINDERS=(int, 2),
    CELERY_BROKER_URL=(str, "redis://localhost:6379/0"),
)
environ.Env.read_env(BASE_DIR / ".env")


def _optional_int(value: str) -> int:
    """Blank env values (as in .env.example) mean "not configured"."""
    return int(value) if value.strip() else 0


SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")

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
ORGANIZATION_TIMEZONE = env("ORGANIZATION_TIMEZONE")

LOGIN_URL = "dashboard:login"
LOGIN_REDIRECT_URL = "dashboard:overview"
LOGOUT_REDIRECT_URL = "dashboard:login"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Discord (all IDs come from configuration; never hard-coded).
DISCORD_BOT_TOKEN = env("DISCORD_BOT_TOKEN")
DISCORD_GUILD_ID = _optional_int(env("DISCORD_GUILD_ID"))
DISCORD_REPORTS_CHANNEL_ID = _optional_int(env("DISCORD_REPORTS_CHANNEL_ID"))
DISCORD_ANNOUNCEMENTS_CHANNEL_ID = _optional_int(env("DISCORD_ANNOUNCEMENTS_CHANNEL_ID"))

# Daily defaults; can be overridden by DailyConfig in the database.
DAILY_SEND_TIME = env("DAILY_SEND_TIME")
DAILY_MAX_REMINDERS = env("DAILY_MAX_REMINDERS")

# Celery: broker holds queued work; PostgreSQL stays the source of truth.
CELERY_BROKER_URL = env("CELERY_BROKER_URL")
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
