from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from .models import Task

User = get_user_model()


class TaskSecurityTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user1 = User.objects.create_user(
            username="security_user1",
            password="test-password"
        )

        cls.user2 = User.objects.create_user(
            username="security_user2",
            password="test-password"
        )

        cls.task1 = Task.objects.create(
            owner=cls.user1,
            title="User One Task"
        )

        cls.task2 = Task.objects.create(
            owner=cls.user2,
            title="User Two Task"
        )

    def setUp(self):
        self.client.force_login(self.user1)

    def test_unauthorized_view(self):
        response = self.client.get(
            reverse("tasks:task_detail", args=[self.task2.id])
        )

        self.assertEqual(response.status_code, 404)

    def test_unauthorized_rename(self):
        response = self.client.post(
            reverse("tasks:task_rename", args=[self.task2.id]),
            {"title": "Unauthorized Change"}
        )

        self.assertEqual(response.status_code, 404)

        self.task2.refresh_from_db()
        self.assertEqual(self.task2.title, "User Two Task")

    def test_unauthorized_complete(self):
        response = self.client.post(
            reverse("tasks:task_status", args=[self.task2.id]),
            {"status": "Done"}
        )

        self.assertEqual(response.status_code, 404)

        self.task2.refresh_from_db()
        self.assertEqual(self.task2.status, Task.Status.OPEN)

    def test_unauthorized_reopen(self):
        self.task2.status = Task.Status.DONE
        self.task2.save()

        response = self.client.post(
            reverse("tasks:task_status", args=[self.task2.id]),
            {"status": "Open"}
        )

        self.assertEqual(response.status_code, 404)

        self.task2.refresh_from_db()
        self.assertEqual(self.task2.status, Task.Status.DONE)

    def test_unauthorized_delete(self):
        response = self.client.post(
            reverse("tasks:task_delete", args=[self.task2.id])
        )

        self.assertEqual(response.status_code, 404)

        self.assertTrue(
            Task.objects.filter(id=self.task2.id).exists()
        )

    def test_invalid_sessions_redirect_directly_to_login_without_mutation(self):
        routes = (
            ("get", reverse("tasks:task_list"), {}),
            ("get", reverse("tasks:task_detail", args=[self.task1.id]), {}),
            ("get", reverse("tasks:task_create"), {}),
            ("get", reverse("tasks:task_rename", args=[self.task1.id]), {}),
            ("get", reverse("tasks:task_delete", args=[self.task1.id]), {}),
            ("post", reverse("tasks:task_create"), {"title": "Rejected creation"}),
            ("post", reverse("tasks:task_rename", args=[self.task1.id]),
             {"title": "Rejected rename"}),
            ("post", reverse("tasks:task_status", args=[self.task1.id]),
             {"status": "Done"}),
            ("post", reverse("tasks:task_delete", args=[self.task1.id]), {}),
        )
        original_tasks = list(Task.objects.order_by("pk").values())

        for state in ("missing", "unknown", "expired", "invalidated"):
            for method, url, data in routes:
                with self.subTest(state=state, method=method, url=url):
                    client = Client(enforce_csrf_checks=True)
                    client.force_login(self.user1)
                    response = client.get(
                        reverse("tasks:task_create"), secure=True,
                    )
                    self.assertEqual(response.status_code, 200)
                    token = client.cookies[settings.CSRF_COOKIE_NAME].value
                    key = client.cookies[settings.SESSION_COOKIE_NAME].value
                    if state == "missing":
                        del client.cookies[settings.SESSION_COOKIE_NAME]
                    elif state == "unknown":
                        unknown_key = "a" * 32
                        self.assertFalse(
                            Session.objects.filter(session_key=unknown_key).exists(),
                        )
                        client.cookies[settings.SESSION_COOKIE_NAME] = unknown_key
                    elif state == "expired":
                        Session.objects.filter(session_key=key).update(
                            expire_date=timezone.now() - timedelta(seconds=1),
                        )
                    else:
                        Session.objects.filter(session_key=key).delete()

                    response = getattr(client, method)(
                        url,
                        data,
                        secure=True,
                        HTTP_X_CSRFTOKEN=token,
                        HTTP_REFERER="https://testserver/tasks/new/",
                    )

                    self.assertRedirects(
                        response, "/login/", fetch_redirect_response=False,
                    )
                    self.assertEqual(
                        list(Task.objects.order_by("pk").values()), original_tasks,
                    )
                    self.assertNotContains(
                        response, self.task1.title, status_code=302,
                    )

    def test_owner_manipulation(self):
        response = self.client.post(
            reverse("tasks:task_create"),
            {
                "title": "Ownership Test",
                "owner": self.user2.id,
                "status": "Done"
            }
        )

        self.assertEqual(response.status_code, 302)

        task = Task.objects.get(title="Ownership Test")

        self.assertEqual(task.owner, self.user1)
        self.assertEqual(task.status, Task.Status.OPEN)

    def test_missing_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user1)

        response = csrf_client.post(
            reverse("tasks:task_delete", args=[self.task1.id])
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Task.objects.filter(id=self.task1.id).exists()
        )

    def test_state_changing_get_requests(self):
        response = self.client.get(
            reverse("tasks:task_status", args=[self.task1.id])
        )
        self.assertEqual(response.status_code, 405)

        response = self.client.get(
            reverse("tasks:task_delete", args=[self.task1.id])
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "tasks/task_confirm_delete.html"
        )

        self.task1.refresh_from_db()
        self.assertEqual(self.task1.status, Task.Status.OPEN)

    def test_invalid_task_status(self):
        original_status = self.task1.status
        original_title = self.task1.title

        for data in [{"status": "Invalid"}, {"status": ""}, {}]:
            with self.subTest(data=data):
                response = self.client.post(
                    reverse("tasks:task_status",
                            args=[self.task1.id]),
                    data
                )
                self.assertEqual(response.status_code, 400)
                self.task1.refresh_from_db()
                self.assertEqual(self.task1.status, original_status)
                self.assertEqual(self.task1.title, original_title)

    def test_invalid_task_title(self):
        for title in ["", "   ", "A" * 1025]:
            with self.subTest(title=title):
                count = Task.objects.count()

                response = self.client.post(
                    reverse("tasks:task_create"),
                    {"title": title}
                )

                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertEqual(Task.objects.count(), count)
