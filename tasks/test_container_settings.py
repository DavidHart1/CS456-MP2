import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import Client, SimpleTestCase, override_settings


class ContainerSettingsTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        package = self.root / "secure_task_manager"
        package.mkdir()
        source = Path(__file__).resolve().parent.parent / "secure_task_manager"
        for name in ("__init__.py", "settings.py", "container_settings.py"):
            shutil.copyfile(source / name, package / name)
        self.environment = os.environ.copy()
        for name in ("DJANGO_SECRET_KEY", "DJANGO_DEMO_PASSWORD", "PYTHON_DOTENV_DISABLED"):
            self.environment.pop(name, None)

    def read_settings(self, module="container_settings"):
        return subprocess.run(
            [
                sys.executable, "-c",
                "import importlib,json,sys; "
                "s=importlib.import_module('secure_task_manager.'+sys.argv[1]); "
                "print(json.dumps({k:getattr(s,k) for k in "
                "('DEBUG','ALLOWED_HOSTS','DATABASES','CSRF_COOKIE_SECURE',"
                "'CSRF_TRUSTED_ORIGINS','SECURE_SSL_REDIRECT','SECURE_PROXY_SSL_HEADER',"
                "'SESSION_ENGINE','SESSION_COOKIE_SECURE','SESSION_COOKIE_HTTPONLY',"
                "'SESSION_COOKIE_SAMESITE')},default=str))",
                module,
            ],
            cwd=self.root, env=self.environment, capture_output=True, text=True,
        )

    def test_container_profile_is_secure_and_separate_from_host_database(self):
        self.environment["DJANGO_SECRET_KEY"] = "test-only-container-secret"
        result = self.read_settings()
        self.assertEqual(result.returncode, 0, result.stderr)
        values = json.loads(result.stdout)
        self.assertFalse(values["DEBUG"])
        self.assertEqual(values["ALLOWED_HOSTS"], ["localhost", "127.0.0.1"])
        self.assertEqual(values["DATABASES"]["default"]["NAME"], "/data/db.sqlite3")
        self.assertEqual(values["CSRF_TRUSTED_ORIGINS"], ["https://localhost:8443"])
        self.assertTrue(values["SECURE_SSL_REDIRECT"])
        self.assertEqual(values["SECURE_PROXY_SSL_HEADER"], ["HTTP_X_FORWARDED_PROTO", "https"])
        self.assertTrue(values["CSRF_COOKIE_SECURE"])
        self.assertTrue(values["SESSION_COOKIE_SECURE"])
        self.assertTrue(values["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(values["SESSION_COOKIE_SAMESITE"], "Lax")
        self.assertEqual(values["SESSION_ENGINE"], "django.contrib.sessions.backends.db")

    def test_empty_secret_is_rejected_without_echoing_configuration(self):
        self.environment["DJANGO_SECRET_KEY"] = ""
        result = self.read_settings()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Set a nonempty DJANGO_SECRET_KEY", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_container_profile_reuses_literal_dotenv_without_requiring_seed_password(self):
        (self.root / ".env").write_text(
            "DJANGO_SECRET_KEY='synthetic-${NOT_EXPANDED} # literal'\n",
            encoding="utf-8",
        )
        result = self.read_settings()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["DATABASES"]["default"]["NAME"], "/data/db.sqlite3")

    def test_proxy_boundary_redirects_http_and_preserves_csrf_enforcement(self):
        self.environment["DJANGO_SECRET_KEY"] = "test-only-container-secret"
        result = self.read_settings()
        self.assertEqual(result.returncode, 0, result.stderr)
        values = json.loads(result.stdout)
        boundary = {name: values[name] for name in (
            "ALLOWED_HOSTS", "CSRF_COOKIE_SECURE", "CSRF_TRUSTED_ORIGINS",
            "SECURE_SSL_REDIRECT", "SECURE_PROXY_SSL_HEADER",
        )}
        with override_settings(**boundary):
            client = Client(enforce_csrf_checks=True, HTTP_HOST="localhost:8443")
            response = client.get("/login/")
            self.assertEqual(response.status_code, 301)
            self.assertEqual(response["Location"], "https://localhost:8443/login/")
            response = client.get("/login/", HTTP_X_FORWARDED_PROTO="https")
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.cookies["csrftoken"]["secure"])
            response = client.post("/login/", HTTP_X_FORWARDED_PROTO="https")
            self.assertEqual(response.status_code, 403)
            response = client.get(
                "/login/", HTTP_HOST="untrusted.invalid", HTTP_X_FORWARDED_PROTO="https",
            )
            self.assertEqual(response.status_code, 400)
