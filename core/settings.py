import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
APPS_DIR = BASE_DIR / "apps"


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


SECRET_KEY = os.environ.get(
    "SECRET_KEY", "django-insecure-sherpa-development-key-change-me"
)
DEBUG = env_bool("DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.postgres",
    "django.contrib.gis",
    "rest_framework",
    "django_filters",
    "anymail",
    "core",
    "apps.acceso",
    "apps.cartografia.apps.CartografiaConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.cartografia.middleware.CartografiaLoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [APPS_DIR / "templates"],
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

WSGI_APPLICATION = "core.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("POSTGRES_DB", "sherpa"),
        "USER": os.environ.get("POSTGRES_USER", "sherpa"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "sherpa"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-mx"
TIME_ZONE = "America/Mexico_City"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [APPS_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = APPS_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "cartografia:index"
LOGOUT_REDIRECT_URL = "index"

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", not DEBUG)
SESSION_COOKIE_AGE = int(
    os.environ.get("SESSION_COOKIE_AGE", str(12 * 60 * 60))
)
SECURE_REFERRER_POLICY = "same-origin"

MAGIC_LINK_TTL_MINUTES = int(
    os.environ.get("MAGIC_LINK_TTL_MINUTES", "15")
)
MAGIC_LINK_WINDOW_MINUTES = int(
    os.environ.get("MAGIC_LINK_WINDOW_MINUTES", "15")
)
MAGIC_LINK_MAX_PER_EMAIL = int(
    os.environ.get("MAGIC_LINK_MAX_PER_EMAIL", "5")
)
MAGIC_LINK_MAX_PER_IP = int(
    os.environ.get("MAGIC_LINK_MAX_PER_IP", "20")
)
MAGIC_LINK_REQUIRED_PERMISSION = os.environ.get(
    "MAGIC_LINK_REQUIRED_PERMISSION",
    "cartografia.view_seccion",
)

CARTO_BASEMAPS_API_KEY = os.environ.get("CARTO_BASEMAPS_API_KEY", "")

EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    "anymail.backends.mailgun.EmailBackend",
)
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL",
    "Sherpa <postmaster@tlax.net>",
)
SERVER_EMAIL = os.environ.get(
    "SERVER_EMAIL",
    "postmaster@tlax.net",
)
EMAIL_SUBJECT_PREFIX = os.environ.get(
    "EMAIL_SUBJECT_PREFIX",
    "[Sherpa] ",
)
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", "30"))

ANYMAIL = {
    "MAILGUN_API_KEY": os.environ.get("MAILGUN_API_KEY", ""),
    "MAILGUN_SENDER_DOMAIN": os.environ.get(
        "MAILGUN_SENDER_DOMAIN",
        "tlax.net",
    ),
}

if os.environ.get("MAILGUN_API_URL"):
    ANYMAIL["MAILGUN_API_URL"] = os.environ["MAILGUN_API_URL"]

if os.environ.get("MAILGUN_WEBHOOK_SIGNING_KEY"):
    ANYMAIL["MAILGUN_WEBHOOK_SIGNING_KEY"] = os.environ[
        "MAILGUN_WEBHOOK_SIGNING_KEY"
    ]

if os.environ.get("GEOS_LIBRARY_PATH"):
    GEOS_LIBRARY_PATH = os.environ["GEOS_LIBRARY_PATH"]
if os.environ.get("GDAL_LIBRARY_PATH"):
    GDAL_LIBRARY_PATH = os.environ["GDAL_LIBRARY_PATH"]
