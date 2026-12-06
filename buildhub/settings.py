"""Django settings for the BuildHub project."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Secrets and database credentials live in .env (never committed to Git).
load_dotenv(BASE_DIR / '.env')


def get_env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise ImproperlyConfigured(
            f'Missing required environment variable: {name}. Add it to your .env file.'
        )
    return value


DEBUG = get_env('DJANGO_DEBUG', 'True').lower() == 'true'
SECRET_KEY = get_env(
    'DJANGO_SECRET_KEY',
    'django-insecure-development-only-change-before-deployment'
    if DEBUG else None,
    required=not DEBUG,
)
ALLOWED_HOSTS = [
    host.strip()
    for host in get_env('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
    if host.strip()
]
render_hostname = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if render_hostname and render_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_hostname)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'projects',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'buildhub.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'buildhub.wsgi.application'

# Default to SQLite for local development when .env is absent or USE_SQLITE is omitted.
# Set USE_SQLITE=False in .env and provide the DB_* values for PostgreSQL/Supabase.
USE_SQLITE = get_env('USE_SQLITE', 'True').lower() == 'true'

if USE_SQLITE:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    # PostgreSQL / Supabase (Supabase is PostgreSQL).
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': get_env('DB_NAME', required=True),
            'USER': get_env('DB_USER', required=True),
            'PASSWORD': get_env('DB_PASSWORD', required=True),
            'HOST': get_env('DB_HOST', 'localhost'),
            'PORT': get_env('DB_PORT', '5432'),
            'OPTIONS': {'sslmode': get_env('DB_SSLMODE', 'prefer')},
        }
    }

# Custom user model (adds role, contact number, profile photo).
AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:dashboard'
LOGOUT_REDIRECT_URL = 'accounts:login'

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Manila'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

supabase_s3_env = {
    'SUPABASE_S3_ACCESS_KEY_ID': get_env('SUPABASE_S3_ACCESS_KEY_ID'),
    'SUPABASE_S3_SECRET_ACCESS_KEY': get_env('SUPABASE_S3_SECRET_ACCESS_KEY'),
    'SUPABASE_S3_BUCKET': get_env('SUPABASE_S3_BUCKET'),
    'SUPABASE_S3_ENDPOINT_URL': get_env('SUPABASE_S3_ENDPOINT_URL'),
    'SUPABASE_S3_REGION': get_env('SUPABASE_S3_REGION'),
}
configured_s3_env = {name: value for name, value in supabase_s3_env.items() if value}
if configured_s3_env and len(configured_s3_env) != len(supabase_s3_env):
    missing_s3_settings = sorted(set(supabase_s3_env) - set(configured_s3_env))
    raise ImproperlyConfigured(
        'Missing Supabase Storage settings: '
        + ', '.join(missing_s3_settings)
    )

default_storage = (
    {
        'BACKEND': 'storages.backends.s3.S3Storage',
        'OPTIONS': {
            'access_key': supabase_s3_env['SUPABASE_S3_ACCESS_KEY_ID'],
            'secret_key': supabase_s3_env['SUPABASE_S3_SECRET_ACCESS_KEY'],
            'bucket_name': supabase_s3_env['SUPABASE_S3_BUCKET'],
            'endpoint_url': supabase_s3_env['SUPABASE_S3_ENDPOINT_URL'],
            'region_name': supabase_s3_env['SUPABASE_S3_REGION'],
            'addressing_style': 'path',
            'file_overwrite': False,
        },
    }
    if configured_s3_env
    else {'BACKEND': 'django.core.files.storage.FileSystemStorage'}
)
STORAGES = {
    'default': default_storage,
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Use the console backend by default so password-reset emails are visible during
# local development. Configure SMTP variables for deployed environments.
EMAIL_BACKEND = get_env(
    'DJANGO_EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend',
)
EMAIL_HOST = get_env('DJANGO_EMAIL_HOST', '')
EMAIL_PORT = int(get_env('DJANGO_EMAIL_PORT', '587'))
EMAIL_HOST_USER = get_env('DJANGO_EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = get_env('DJANGO_EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = get_env('DJANGO_EMAIL_USE_TLS', 'True').lower() == 'true'
DEFAULT_FROM_EMAIL = get_env('DJANGO_DEFAULT_FROM_EMAIL', 'BuildHub <noreply@buildhub.local>')

# Keep transport security configurable for local HTTP while enforcing HTTPS in production.
SECURE_SSL_REDIRECT = get_env('DJANGO_SECURE_SSL_REDIRECT', 'False').lower() == 'true'
SESSION_COOKIE_SECURE = get_env('DJANGO_SESSION_COOKIE_SECURE', 'False').lower() == 'true'
CSRF_COOKIE_SECURE = get_env('DJANGO_CSRF_COOKIE_SECURE', 'False').lower() == 'true'
SECURE_HSTS_SECONDS = int(get_env('DJANGO_SECURE_HSTS_SECONDS', '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = get_env('DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS', 'False').lower() == 'true'
SECURE_HSTS_PRELOAD = get_env('DJANGO_SECURE_HSTS_PRELOAD', 'False').lower() == 'true'
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in get_env('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
if render_hostname:
    render_origin = f'https://{render_hostname}'
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)
