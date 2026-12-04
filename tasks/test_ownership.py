from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import Task

User = get_user_model()


class TaskOwnershipTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user1 = User.objects.create_user(
            username="ownership_user1",
            password="test-password",
        )

        cls.user2 = User.objects.create_user(
            username="ownership_user2",
            password="test-password",
        )

        cls.admin = User.objects.create_user(
            username="ownership_admin",
            password="test-password",
        )

        administrator = Group.objects.get(
            name="Administrator"
        )
        cls.admin.groups.add(administrator)

        cls.task1 = Task.objects.create(
            owner=cls.user1,
            title="Private Task One",
        )

        cls.task2 = Task.objects.create(
            owner=cls.user2,
            title="Private Task Two",
        )

        cls.admin_task = Task.objects.create(
            owner=cls.admin,
            title="Private Admin Task",
        )

    def test_administrator_role(self):
        self.assertTrue(
            self.admin.has_perm(
                "tasks.view_account_directory"
            )
        )
        self.assertFalse(self.admin.is_staff)
        self.assertFalse(self.admin.is_superuser)

    def test_task_list_isolation(self):
        accounts = [
            self.user1,
            self.user2,
            self.admin,
        ]

        for account in accounts:
            with self.subTest(account=account.username):
                self.client.force_login(account)

                response = self.client.get(
                    reverse("tasks:task_list")
                )

                self.assertEqual(response.status_code, 200)

                expected = Task.objects.filter(
                    owner=account
                ).order_by("id")

                self.assertQuerySetEqual(
                    response.context["tasks"],
                    expected,
                )

                for task in Task.objects.exclude(
                    owner=account
                ):
                    self.assertNotContains(
                        response, task.title
                    )

    def test_owner_crud_operations(self):
        for account in [
            self.user1,
            self.user2,
            self.admin,
        ]:
            with self.subTest(account=account.username):
                self.client.force_login(account)

                response = self.client.post(
                    reverse("tasks:task_create"),
                    {
                        "title": "New Ownership Task",
                        "owner": self.user2.id,
                    },
                )

                self.assertEqual(response.status_code, 302)

                task = Task.objects.get(
                    owner=account,
                    title="New Ownership Task",
                )

                response = self.client.get(
                    reverse(
                        "tasks:task_detail",
                        args=[task.id],
                    )
                )
                self.assertEqual(response.status_code, 200)

                response = self.client.get(
                    reverse(
                        "tasks:task_rename",
                        args=[task.id],
                    )
                )
                self.assertEqual(response.status_code, 200)

                response = self.client.post(
                    reverse(
                        "tasks:task_rename",
                        args=[task.id],
                    ),
                    {"title": "Renamed Ownership Task"},
                )
                self.assertEqual(response.status_code, 302)

                task.refresh_from_db()
                self.assertEqual(
                    task.title,
                    "Renamed Ownership Task",
                )

                for status in ["Done", "Open"]:
                    response = self.client.post(
                        reverse(
                            "tasks:task_status",
                            args=[task.id],
                        ),
                        {"status": status},
                    )
                    self.assertEqual(
                        response.status_code, 302
                    )

                    task.refresh_from_db()
                    self.assertEqual(task.status, status)
                    self.assertEqual(task.owner, account)
                    self.assertEqual(
                        task.title,
                        "Renamed Ownership Task",
                    )

                response = self.client.get(
                    reverse(
                        "tasks:task_delete",
                        args=[task.id],
                    )
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(
                    Task.objects.filter(id=task.id).exists()
                )

                response = self.client.post(
                    reverse(
                        "tasks:task_delete",
                        args=[task.id],
                    )
                )
                self.assertEqual(response.status_code, 302)

                self.assertFalse(
                    Task.objects.filter(id=task.id).exists()
                )

    def test_cross_account_access_denied(self):
        accounts = [
            self.user1,
            self.user2,
            self.admin,
        ]

        missing_id = max(
            Task.objects.values_list("id", flat=True)
        ) + 1

        for account in accounts:
            self.client.force_login(account)

            for task in Task.objects.exclude(
                owner=account
            ):
                routes = [
                    ("get", "task_detail", {}),
                    ("get", "task_rename", {}),
                    (
                        "post",
                        "task_rename",
                        {"title": "Unauthorized Rename"},
                    ),
                    (
                        "post",
                        "task_status",
                        {"status": "Done"},
                    ),
                    (
                        "post",
                        "task_status",
                        {"status": "Open"},
                    ),
                    ("get", "task_delete", {}),
                    ("post", "task_delete", {}),
                ]

                for method, route, data in routes:
                    with self.subTest(
                        account=account.username,
                        task=task.id,
                        method=method,
                        route=route,
                        data=data,
                    ):
                        before = list(
                            Task.objects.order_by(
                                "id"
                            ).values()
                        )

                        response = getattr(
                            self.client, method
                        )(
                            reverse(
                                f"tasks:{route}",
                                args=[task.id],
                            ),
                            data,
                        )

                        missing_response = getattr(
                            self.client, method
                        )(
                            reverse(
                                f"tasks:{route}",
                                args=[missing_id],
                            ),
                            data,
                        )

                        self.assertEqual(
                            response.status_code, 404
                        )
                        self.assertEqual(
                            response.status_code,
                            missing_response.status_code,
                        )
                        self.assertEqual(
                            response.content,
                            missing_response.content,
                        )
                        self.assertNotContains(
                            response,
                            task.title,
                            status_code=404,
                        )
                        self.assertEqual(
                            list(
                                Task.objects.order_by(
                                    "id"
                                ).values()
                            ),
                            before,
                        )

    def test_owner_cannot_be_reassigned(self):
        for account in [
            self.user1,
            self.user2,
            self.admin,
        ]:
            with self.subTest(account=account.username):
                self.client.force_login(account)

                task = Task.objects.filter(
                    owner=account
                ).first()

                other = User.objects.exclude(
                    id=account.id
                ).first()

                response = self.client.post(
                    reverse(
                        "tasks:task_rename",
                        args=[task.id],
                    ),
                    {
                        "title": "Updated Task",
                        "owner": other.id,
                        "status": "Done",
                    },
                )

                self.assertEqual(response.status_code, 302)

                task.refresh_from_db()

                self.assertEqual(task.owner, account)
                self.assertEqual(task.title, "Updated Task")
                self.assertEqual(
                    task.status,
                    Task.Status.OPEN,
                )
