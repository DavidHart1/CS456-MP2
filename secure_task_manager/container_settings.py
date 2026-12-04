from django.core.exceptions import ImproperlyConfigured

from .settings import SECRET_KEY

if not SECRET_KEY:
    raise ImproperlyConfigured("Set a nonempty DJANGO_SECRET_KEY for the container.")

DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": "/data/db.sqlite3",
    }
}
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = ["https://localhost:8443"]
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
