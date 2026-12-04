from io import StringIO

from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.hashers import identify_hasher
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings

from .models import Task


User = get_user_model()
TEST_DEMO_PASSWORD = "test-only-demo-password"


@override_settings(DEMO_PASSWORD=TEST_DEMO_PASSWORD)
class DemoSeedTests(TestCase):
    def test_first_initialization_creates_exact_accounts_roles_and_samples(self):
        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(
            set(User.objects.values_list("username", flat=True)),
            {"user1", "user2", "admin"},
        )
        for username in ("user1", "user2", "admin"):
            with self.subTest(username=username):
                user = User.objects.get(username=username)
                self.assertTrue(user.is_active)
                self.assertFalse(user.is_staff)
                self.assertFalse(user.is_superuser)
                self.assertEqual(
                    user.groups.filter(name="Administrator").exists(),
                    username == "admin",
                )
                self.assertEqual(
                    user.has_perm("tasks.view_account_directory"),
                    username == "admin",
                )

        self.assertEqual(Task.objects.count(), 2)
        for username in ("user1", "user2"):
            with self.subTest(owner=username):
                task = Task.objects.get(owner__username=username)
                self.assertEqual(task.status, Task.Status.OPEN)
                self.assertTrue(task.title)
                self.assertEqual(task.title, task.title.strip())
                self.assertLessEqual(len(task.title), 1024)

    def test_configured_password_uses_independent_supported_salted_hashes(self):
        call_command("seed_demo", stdout=StringIO())

        hashes = []
        for username in ("user1", "user2", "admin"):
            with self.subTest(username=username):
                user = User.objects.get(username=username)
                self.assertNotEqual(user.password, TEST_DEMO_PASSWORD)
                self.assertTrue(identify_hasher(user.password).algorithm)
                self.assertTrue(user.check_password(TEST_DEMO_PASSWORD))
                self.assertFalse(user.check_password("incorrect-demo-password"))
                hashes.append(user.password)

        self.assertEqual(len(set(hashes)), 3)

    def test_all_seeded_accounts_can_sign_in_with_configured_credentials(self):
        call_command("seed_demo", stdout=StringIO())

        for username in ("user1", "user2", "admin"):
            with self.subTest(username=username):
                client = Client()
                response = client.post(
                    "/login/",
                    {"username": username, "password": TEST_DEMO_PASSWORD},
                    secure=True,
                )

                self.assertRedirects(
                    response, "/tasks/", fetch_redirect_response=False,
                )
                self.assertEqual(
                    client.session[SESSION_KEY],
                    str(User.objects.get(username=username).pk),
                )

    def test_repeated_initialization_preserves_user_ids_hashes_and_sample_rows(self):
        call_command("seed_demo", stdout=StringIO())
        users_before = list(
            User.objects.order_by("pk").values(
                "pk", "username", "password", "is_active", "is_staff", "is_superuser",
            ),
        )
        tasks_before = list(
            Task.objects.order_by("pk").values("pk", "owner_id", "title", "status"),
        )

        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(
            list(User.objects.order_by("pk").values(
                "pk", "username", "password", "is_active", "is_staff", "is_superuser",
            )),
            users_before,
        )
        self.assertEqual(
            list(Task.objects.order_by("pk").values(
                "pk", "owner_id", "title", "status",
            )),
            tasks_before,
        )
        self.assertTrue(
            User.objects.get(username="admin").has_perm(
                "tasks.view_account_directory",
            ),
        )

    def test_reinitialization_preserves_edits_deletion_and_new_task(self):
        call_command("seed_demo", stdout=StringIO())
        Task.objects.get(owner__username="user1").delete()
        remaining_sample = Task.objects.get(owner__username="user2")
        remaining_sample.title = "Renamed and completed sample"
        remaining_sample.status = Task.Status.DONE
        remaining_sample.save()
        Task.objects.create(
            owner=User.objects.get(username="user1"),
            title="New personal task",
        )
        expected_tasks = list(
            Task.objects.order_by("pk").values("pk", "owner_id", "title", "status"),
        )

        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(
            list(Task.objects.order_by("pk").values(
                "pk", "owner_id", "title", "status",
            )),
            expected_tasks,
        )

    def test_reinitialization_does_not_restore_samples_when_all_are_deleted(self):
        call_command("seed_demo", stdout=StringIO())
        Task.objects.all().delete()

        call_command("seed_demo", stdout=StringIO())

        self.assertFalse(Task.objects.exists())
        self.assertEqual(User.objects.count(), 3)

    def test_username_collision_rolls_back_initialization_and_allows_retry(self):
        existing_user = User.objects.create_user(
            username="user2",
            password="existing-account-password",
        )
        original_hash = existing_user.password

        with self.assertRaisesMessage(CommandError, "Demo initialization failed"):
            call_command("seed_demo", stdout=StringIO())

        self.assertEqual(list(User.objects.values_list("pk", flat=True)), [existing_user.pk])
        existing_user.refresh_from_db()
        self.assertEqual(existing_user.password, original_hash)
        self.assertFalse(Task.objects.exists())

        existing_user.delete()
        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(
            set(User.objects.values_list("username", flat=True)),
            {"user1", "user2", "admin"},
        )
        self.assertEqual(Task.objects.count(), 2)

    def test_first_initialization_requires_password_and_can_retry(self):
        for password in (None, ""):
            with self.subTest(password=password):
                with override_settings(DEMO_PASSWORD=password):
                    with self.assertRaisesMessage(CommandError, "DJANGO_DEMO_PASSWORD"):
                        call_command("seed_demo", stdout=StringIO())

                self.assertFalse(User.objects.exists())
                self.assertFalse(Task.objects.exists())

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(User.objects.count(), 3)
        self.assertEqual(Task.objects.count(), 2)

    def test_reinitialization_needs_no_password_and_preserves_existing_hashes(self):
        call_command("seed_demo", stdout=StringIO())
        original_hashes = list(
            User.objects.order_by("pk").values_list("password", flat=True),
        )

        with override_settings(DEMO_PASSWORD=None):
            call_command("seed_demo", stdout=StringIO())

        self.assertEqual(
            list(User.objects.order_by("pk").values_list("password", flat=True)),
            original_hashes,
        )
