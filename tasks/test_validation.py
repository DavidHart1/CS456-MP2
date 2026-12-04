from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Task

User = get_user_model()


class TaskValidationTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="validation_user",
            password="test-password",
        )

        cls.task = Task.objects.create(
            owner=cls.user,
            title="Original Task",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def snapshot(self):
        return list(Task.objects.order_by("pk").values())

    def test_valid_title_boundaries(self):
        for title in ["A", "A" * 1024, "  Trimmed Title  "]:
            with self.subTest(title=title):
                response = self.client.post(
                    reverse("tasks:task_create"),
                    {"title": title},
                )

                self.assertEqual(response.status_code, 302)

                self.assertTrue(
                    Task.objects.filter(
                        owner=self.user,
                        title=title.strip(),
                    ).exists()
                )

                response = self.client.post(
                    reverse(
                        "tasks:task_rename",
                        args=[self.task.id],
                    ),
                    {"title": title},
                )

                self.assertEqual(response.status_code, 302)

                self.task.refresh_from_db()
                self.assertEqual(
                    self.task.title, title.strip()
                )

    def test_invalid_titles_leave_records_unchanged(self):
        routes = [
            reverse("tasks:task_create"),
            reverse(
                "tasks:task_rename",
                args=[self.task.id],
            ),
        ]

        for url in routes:
            for title in ["", "   ", "A" * 1025]:
                with self.subTest(url=url, title=title):
                    before = self.snapshot()

                    response = self.client.post(
                        url, {"title": title}
                    )

                    self.assertEqual(response.status_code, 200)
                    self.assertIn(
                        "title", response.context["form"].errors
                    )
                    self.assertEqual(self.snapshot(), before)

    def test_invalid_task_forms_retain_title_and_associate_errors(self):
        title = "A" * 1025
        urls = [
            reverse("tasks:task_create"),
            reverse("tasks:task_rename", args=[self.task.id]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.post(url, {"title": title})
                self.assertContains(response, f'value="{title}"')
                self.assertContains(response, 'aria-invalid="true"')
                self.assertContains(
                    response,
                    'aria-describedby="id_title_helptext id_title_error"',
                )
                self.assertContains(response, 'id="id_title_error"', count=1)
                self.assertContains(response, 'id="id_title_helptext"', count=1)
                self.assertContains(response, '<label for="id_title"', count=1)

    def test_malformed_task_ids(self):
        for task_id in ["abc", "-1", "1.5", "invalid"]:
            routes = [
                ("get", f"/tasks/{task_id}/", {}),
                ("get", f"/tasks/{task_id}/edit/", {}),
                ("post", f"/tasks/{task_id}/edit/",
                 {"title": "Invalid Update"}),
                ("post", f"/tasks/{task_id}/status/",
                 {"status": "Done"}),
                ("get", f"/tasks/{task_id}/delete/", {}),
                ("post", f"/tasks/{task_id}/delete/", {}),
            ]

            for method, url, data in routes:
                with self.subTest(method=method, url=url):
                    before = self.snapshot()

                    response = getattr(
                        self.client, method
                    )(url, data)

                    self.assertEqual(response.status_code, 404)
                    self.assertEqual(self.snapshot(), before)

    def test_title_html_is_escaped(self):
        title = "<b>Review</b>"

        response = self.client.post(
            reverse("tasks:task_create"),
            {"title": title},
        )
        self.assertEqual(response.status_code, 302)

        task = Task.objects.get(
            owner=self.user,
            title=title,
        )

        for url in [
            reverse("tasks:task_list"),
            reverse(
                "tasks:task_detail", args=[task.id]
            ),
            reverse(
                "tasks:task_delete", args=[task.id]
            ),
        ]:
            response = self.client.get(url)

            self.assertContains(
                response, "&lt;b&gt;Review&lt;/b&gt;"
            )
            self.assertNotContains(response, title)

    def test_sql_like_title_is_stored_as_literal_text(self):
        title = "Review'; DROP TABLE tasks_task; --"

        before_count = Task.objects.count()

        response = self.client.post(
            reverse("tasks:task_create"),
            {"title": title},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Task.objects.count(), before_count + 1
        )
        self.assertTrue(
            Task.objects.filter(
                owner=self.user, title=title
            ).exists()
        )
        self.assertTrue(
            Task.objects.filter(id=self.task.id).exists()
        )

    def test_csrf_protection_for_all_task_mutations(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)

        response = client.get(
            reverse("tasks:task_create"),
            secure=True,
        )
        self.assertEqual(response.status_code, 200)

        token = client.cookies[
            settings.CSRF_COOKIE_NAME
        ].value

        routes = [
            (
                reverse("tasks:task_create"),
                {"title": "CSRF Test Task"},
            ),
            (
                reverse(
                    "tasks:task_rename",
                    args=[self.task.id],
                ),
                {"title": "Updated Task"},
            ),
            (
                reverse(
                    "tasks:task_status",
                    args=[self.task.id],
                ),
                {"status": "Done"},
            ),
            (
                reverse(
                    "tasks:task_delete",
                    args=[self.task.id],
                ),
                {},
            ),
        ]

        for url, data in routes:
            for csrf_token in [None, "invalid-token"]:
                with self.subTest(url=url, token=csrf_token):
                    before = self.snapshot()

                    payload = data.copy()

                    if csrf_token is not None:
                        payload["csrfmiddlewaretoken"] = (
                            csrf_token
                        )

                    response = client.post(
                        url,
                        payload,
                        secure=True,
                        HTTP_REFERER=(
                            "https://testserver/tasks/new/"
                        ),
                    )

                    self.assertEqual(response.status_code, 403)
                    self.assertEqual(self.snapshot(), before)

        for url, data in routes:
            payload = {
                **data,
                "csrfmiddlewaretoken": token,
            }

            response = client.post(
                url,
                payload,
                secure=True,
                HTTP_REFERER=(
                    "https://testserver/tasks/new/"
                ),
            )

            self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Task.objects.filter(
                owner=self.user,
                title="CSRF Test Task",
            ).exists()
        )

        self.assertFalse(
            Task.objects.filter(id=self.task.id).exists()
        )

    def test_unsupported_http_methods(self):
        routes = [
            reverse("tasks:task_list"),
            reverse("tasks:task_create"),
            reverse(
                "tasks:task_detail",
                args=[self.task.id],
            ),
            reverse(
                "tasks:task_rename",
                args=[self.task.id],
            ),
            reverse(
                "tasks:task_status",
                args=[self.task.id],
            ),
            reverse(
                "tasks:task_delete",
                args=[self.task.id],
            ),
        ]

        for url in routes:
            for method in ["put", "patch", "delete"]:
                with self.subTest(url=url, method=method):
                    before = self.snapshot()

                    response = getattr(
                        self.client, method
                    )(url)

                    self.assertEqual(response.status_code, 405)
                    self.assertEqual(self.snapshot(), before)

    def test_get_requests_do_not_mutate_tasks(self):
        routes = [
            (reverse("tasks:task_list"), 200),
            (reverse("tasks:task_create"), 200),
            (
                reverse("tasks:task_detail",
                        args=[self.task.id]), 200
            ),
            (
                reverse("tasks:task_rename",
                        args=[self.task.id]), 200
            ),
            (
                reverse("tasks:task_status",
                        args=[self.task.id]), 405
            ),
            (
                reverse("tasks:task_delete",
                        args=[self.task.id]), 200
            ),
        ]

        for url, expected_status in routes:
            with self.subTest(url=url):
                before = self.snapshot()

                response = self.client.get(url)

                self.assertEqual(
                    response.status_code, expected_status
                )
                self.assertEqual(self.snapshot(), before)
