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
    "core.middleware.ContentSecurityPolicyMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.cartografia.middleware.AdminOcultoMiddleware",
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
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", not DEBUG)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", not DEBUG)
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = int(
    os.environ.get("SESSION_COOKIE_AGE", "28800")
)
SECURE_REFERRER_POLICY = "same-origin"

CSP_POLICY = " ".join(
    [
        "default-src 'self'",
        "base-uri 'self'",
        "object-src 'none'",
        "frame-ancestors 'self'",
        "form-action 'self'",
        "script-src 'self' 'unsafe-inline' "
        "https://cdn.tailwindcss.com https://cdn.jsdelivr.net "
        "https://cdnjs.cloudflare.com https://unpkg.com "
        "https://challenges.cloudflare.com",
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net "
        "https://unpkg.com",
        "img-src 'self' data: blob: https://basemaps.cartocdn.com "
        "https://*.basemaps.cartocdn.com https://unpkg.com",
        "font-src 'self' data: https://cdn.jsdelivr.net",
        "connect-src 'self' https://challenges.cloudflare.com",
        "frame-src 'self' https://maps.google.com https://www.google.com "
        "https://challenges.cloudflare.com",
        "worker-src 'self' blob:",
        "manifest-src 'self'",
    ]
)
CSP_REPORT_ONLY = env_bool("CSP_REPORT_ONLY", False)
TRUSTED_PROXY_IPS = env_list(
    "TRUSTED_PROXY_IPS",
    "127.0.0.1/32,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7",
)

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
MAGIC_LINK_DAILY_GLOBAL_LIMIT = int(
    os.environ.get("MAGIC_LINK_DAILY_GLOBAL_LIMIT", "30")
)
MAGIC_LINK_DAILY_PER_EMAIL_LIMIT = int(
    os.environ.get("MAGIC_LINK_DAILY_PER_EMAIL_LIMIT", "4")
)
MAGIC_LINK_EMAIL_COOLDOWN_SECONDS = int(
    os.environ.get("MAGIC_LINK_EMAIL_COOLDOWN_SECONDS", "120")
)
CLOUDFLARE_SITE_KEY = os.environ.get("CLOUDFLARE_SITE_KEY", "")
CLOUDFLARE_SECRET_KEY = os.environ.get("CLOUDFLARE_SECRET_KEY", "")
TURNSTILE_TIMEOUT_SECONDS = int(
    os.environ.get("TURNSTILE_TIMEOUT_SECONDS", "5")
)
TURNSTILE_MAX_AGE_SECONDS = int(
    os.environ.get("TURNSTILE_MAX_AGE_SECONDS", "300")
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
