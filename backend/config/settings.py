"""
Django settings for the ABYA backend.

Minimal, production-leaning skeleton. Secrets/env-specific values are read
from environment variables so this file is safe to commit.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("ABYA_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.environ.get("ABYA_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("ABYA_ALLOWED_HOSTS", "*").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    # ABYA apps
    "core",
    "wardrobe",
    "planning",
    # Note: "optimization" and "scoring_app" deliberately do NOT register DRF
    # views/urls of their own. They are plain Python service modules used by
    # the "planning" app's views. See docs/architecture.md.
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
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
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("ABYA_DB_NAME", "abya"),
        "USER": os.environ.get("ABYA_DB_USER", "abya"),
        "PASSWORD": os.environ.get("ABYA_DB_PASSWORD", "abya"),
        "HOST": os.environ.get("ABYA_DB_HOST", "localhost"),
        "PORT": os.environ.get("ABYA_DB_PORT", "5432"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

CORS_ALLOW_ALL_ORIGINS = DEBUG

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- ABYA optimizer configuration (see docs/math-formulation.md) ---
ABYA_OPTIMIZER = {
    "CPSAT_TIME_LIMIT_SECONDS_STAGE1": 10,
    "CPSAT_TIME_LIMIT_SECONDS_STAGE2": 10,
    "BACKTRACKING_MAX_STATES": 2_000_000,
    "BACKTRACKING_TIME_LIMIT_SECONDS": 15,
}
