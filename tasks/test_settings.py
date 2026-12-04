import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase


class EnvironmentSettingsTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        package = self.root / "secure_task_manager"
        package.mkdir()
        self.settings_path = package / "settings.py"
        source = Path(__file__).resolve().parent.parent / "secure_task_manager" / "settings.py"
        shutil.copyfile(source, self.settings_path)
        self.working_directory = self.root / "elsewhere"
        self.working_directory.mkdir()
        self.environment = os.environ.copy()
        for name in ("DJANGO_SECRET_KEY", "DJANGO_DEMO_PASSWORD", "PYTHON_DOTENV_DISABLED"):
            self.environment.pop(name, None)

    def read_settings(self):
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import json, runpy, sys; "
                "settings = runpy.run_path(sys.argv[1]); "
                "print(json.dumps({"
                "'secret_key': settings['SECRET_KEY'], "
                "'demo_password': settings['DEMO_PASSWORD']}))",
                str(self.settings_path),
            ],
            cwd=self.working_directory,
            env=self.environment,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        return json.loads(result.stdout)

    def test_project_env_loads_from_another_directory_and_preserves_literal_values(self):
        (self.root / ".env").write_text(
            "DJANGO_SECRET_KEY='file-secret-${EXPAND_ME}'\n"
            "DJANGO_DEMO_PASSWORD='  file-password # ${EXPAND_ME}  '\n",
            encoding="utf-8",
        )
        self.environment["EXPAND_ME"] = "must-not-be-substituted"

        self.assertEqual(self.read_settings(), {
            "secret_key": "file-secret-${EXPAND_ME}",
            "demo_password": "  file-password # ${EXPAND_ME}  ",
        })

    def test_exported_environment_takes_priority_over_project_env(self):
        (self.root / ".env").write_text(
            "DJANGO_SECRET_KEY=file-secret\n"
            "DJANGO_DEMO_PASSWORD=file-password\n",
            encoding="utf-8",
        )
        self.environment.update(
            DJANGO_SECRET_KEY="exported-secret",
            DJANGO_DEMO_PASSWORD="exported-password",
        )

        self.assertEqual(self.read_settings(), {
            "secret_key": "exported-secret",
            "demo_password": "exported-password",
        })

    def test_project_env_is_optional_and_working_directory_env_is_not_loaded(self):
        self.environment["DJANGO_SECRET_KEY"] = "exported-secret"
        (self.working_directory / ".env").write_text(
            "DJANGO_DEMO_PASSWORD=wrong-directory-password\n",
            encoding="utf-8",
        )

        self.assertEqual(self.read_settings(), {
            "secret_key": "exported-secret",
            "demo_password": None,
        })
