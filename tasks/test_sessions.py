import re
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.sessions.models import Session
from django.http import HttpResponse
from django.test import Client, TestCase, override_settings
from django.urls import path, reverse
from django.views.decorators.http import require_POST

from secure_task_manager.urls import urlpatterns as production_urlpatterns

from .models import Task

User = get_user_model()
READ_URL = "/_session-tests/read/"
WRITE_URL = "/_session-tests/write/"


@login_required(login_url="/login/", redirect_field_name=None)
def protected_read(request):
    task = Task.objects.get(owner=request.user)
    return HttpResponse(task.title)


@login_required(login_url="/login/", redirect_field_name=None)
@require_POST
def protected_write(request):
    Task.objects.filter(owner=request.user).update(title=request.POST["title"])
    request.session["session_test_write"] = True
    return HttpResponse("Saved")


urlpatterns = [
    *production_urlpatterns,
    path("_session-tests/read/", protected_read),
    path("_session-tests/write/", protected_write),
]


@override_settings(ROOT_URLCONF=__name__)
class SessionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "session-contract-password-456!"
        cls.user = User.objects.create_user(
            username="session-user",
            password=cls.password,
        )
        cls.other_user = User.objects.create_user(
            username="other-session-user",
            password=cls.password,
        )
        cls.task = Task.objects.create(
            owner=cls.user,
            title="Private session contract task",
        )

    def setUp(self):
        self.started_at = datetime(2026, 12, 3, 12, tzinfo=UTC)
        self.deadline = self.started_at + timedelta(minutes=30)
        clock = patch("django.utils.timezone.now", return_value=self.started_at)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.client = Client(enforce_csrf_checks=True)

    def csrf_headers(self, client):
        return {
            "secure": True,
            "HTTP_X_CSRFTOKEN": client.cookies[settings.CSRF_COOKIE_NAME].value,
            "HTTP_REFERER": "https://testserver/login/",
        }

    def sign_in(self, client, user=None):
        if user is None:
            user = self.user
        response = client.get("/login/", secure=True)
        self.assertEqual(response.status_code, 200)
        response = client.post(
            "/login/",
            {"username": user.username, "password": self.password},
            **self.csrf_headers(client),
        )
        self.assertRedirects(response, "/tasks/", fetch_redirect_response=False)
        key = client.cookies[settings.SESSION_COOKIE_NAME].value
        stored_session = Session.objects.get(session_key=key)
        self.assertEqual(stored_session.get_decoded()[SESSION_KEY], str(user.pk))
        return key

    def replay_client(self, key):
        client = Client(enforce_csrf_checks=True)
        response = client.get("/login/", secure=True)
        self.assertEqual(response.status_code, 200)
        client.cookies[settings.SESSION_COOKIE_NAME] = key
        return client

    def assert_logout_form(self, response):
        self.assertEqual(response.status_code, 200)
        token = str(response.context["csrf_token"])
        self.assertInHTML(
            f'<form method="post" action="{reverse("logout")}">'
            f'<input type="hidden" name="csrfmiddlewaretoken" value="{token}">'
            '<button type="submit">Sign out</button></form>',
            re.sub(r'\sclass="[^"]*"', "", response.content.decode()),
        )
        self.assertNotContains(response, f'href="{reverse("logout")}"')
        return {"csrfmiddlewaretoken": token}

    def client_in_state(self, state):
        self.clock.return_value = self.started_at
        client = Client(enforce_csrf_checks=True)
        if state in ("expired", "invalidated"):
            key = self.sign_in(client)
            if state == "expired":
                Session.objects.filter(session_key=key).update(
                    expire_date=self.deadline,
                )
                self.clock.return_value = self.deadline
            else:
                Session.objects.filter(session_key=key).delete()
        else:
            response = client.get("/login/", secure=True)
            self.assertEqual(response.status_code, 200)
            if state == "unknown":
                key = "a" * 32
                self.assertFalse(Session.objects.filter(session_key=key).exists())
                client.cookies[settings.SESSION_COOKIE_NAME] = key
        return client

    def test_login_persists_exact_absolute_deadline_in_database(self):
        key = self.sign_in(self.client)

        self.assertEqual(settings.SESSION_ENGINE, "django.contrib.sessions.backends.db")
        self.assertEqual(
            Session.objects.get(session_key=key).expire_date,
            self.deadline,
        )

    def test_session_works_just_before_deadline_but_not_at_or_after_it(self):
        key = self.sign_in(self.client)
        self.clock.return_value = self.deadline - timedelta(microseconds=1)

        response = self.client.get(READ_URL, secure=True)
        self.assertContains(response, self.task.title)

        for instant in (self.deadline, self.deadline + timedelta(microseconds=1)):
            with self.subTest(instant=instant):
                self.clock.return_value = instant
                client = self.replay_client(key)
                response = client.get(READ_URL, secure=True)

                self.assertRedirects(
                    response, "/login/", fetch_redirect_response=False,
                )
                self.assertNotContains(response, self.task.title, status_code=302)

    def test_activity_and_session_writes_do_not_extend_deadline(self):
        key = self.sign_in(self.client)
        self.clock.return_value = self.started_at + timedelta(minutes=10)
        response = self.client.get(READ_URL, secure=True)
        self.assertContains(response, self.task.title)

        response = self.client.post(
            WRITE_URL,
            {"title": "Saved before expiry"},
            **self.csrf_headers(self.client),
        )

        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Saved before expiry")
        self.assertEqual(self.task.owner, self.user)
        self.assertEqual(
            Session.objects.get(session_key=key).expire_date,
            self.deadline,
        )
        self.clock.return_value = self.deadline
        response = self.client.get(READ_URL, secure=True)
        self.assertRedirects(response, "/login/", fetch_redirect_response=False)

    def test_authenticated_login_revisits_preserve_original_deadline_and_identity(self):
        key = self.sign_in(self.client)
        self.clock.return_value = self.started_at + timedelta(minutes=20)

        for method, credentials in (
            ("get", {}),
            ("post", {
                "username": self.other_user.username,
                "password": self.password,
            }),
            ("post", {"username": "unknown", "password": "wrong"}),
        ):
            with self.subTest(method=method, username=credentials.get("username")):
                response = getattr(self.client, method)(
                    "/login/", credentials, **self.csrf_headers(self.client),
                )

                self.assertRedirects(
                    response, "/tasks/", fetch_redirect_response=False,
                )
                self.assertEqual(
                    self.client.cookies[settings.SESSION_COOKIE_NAME].value, key,
                )
                stored_session = Session.objects.get(session_key=key)
                self.assertEqual(
                    stored_session.get_decoded()[SESSION_KEY], str(self.user.pk),
                )
                self.assertEqual(stored_session.expire_date, self.deadline)

    def test_invalid_sessions_cannot_read_or_write_protected_data(self):
        for state in ("missing", "unknown", "expired", "invalidated"):
            for method, url in (("get", READ_URL), ("post", WRITE_URL)):
                with self.subTest(state=state, method=method):
                    client = self.client_in_state(state)
                    response = getattr(client, method)(
                        url,
                        {"title": "Unauthorized change"},
                        **self.csrf_headers(client),
                    )

                    self.task.refresh_from_db()
                    self.assertEqual(self.task.title, "Private session contract task")
                    self.assertRedirects(
                        response, "/login/", fetch_redirect_response=False,
                    )
                    self.assertNotContains(response, self.task.title, status_code=302)
                    self.assertNotIn(SESSION_KEY, client.session)

    def test_stale_form_does_not_write_or_replay_after_reauthentication(self):
        self.sign_in(self.client)
        response = self.client.get(READ_URL, secure=True)
        self.assertContains(response, self.task.title)
        self.clock.return_value = self.deadline

        response = self.client.post(
            WRITE_URL,
            {"title": "Stale form submission"},
            **self.csrf_headers(self.client),
        )

        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Private session contract task")
        self.assertRedirects(response, "/login/", fetch_redirect_response=False)
        self.sign_in(self.client)
        response = self.client.get(READ_URL, secure=True)
        self.assertContains(response, self.task.title)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Private session contract task")

    def test_missing_or_invalid_csrf_on_stale_form_returns_403_without_writing(self):
        for token in (None, "invalid"):
            with self.subTest(token=token):
                client = Client(enforce_csrf_checks=True)
                self.clock.return_value = self.started_at
                self.sign_in(client)
                self.clock.return_value = self.deadline
                headers = self.csrf_headers(client)
                if token is None:
                    del headers["HTTP_X_CSRFTOKEN"]
                else:
                    headers["HTTP_X_CSRFTOKEN"] = token

                response = client.post(
                    WRITE_URL, {"title": "CSRF attempt"}, **headers,
                )

                self.assertEqual(response.status_code, 403)
                self.task.refresh_from_db()
                self.assertEqual(self.task.title, "Private session contract task")

    def test_logout_deletes_current_session_and_old_key_cannot_read_or_write(self):
        key = self.sign_in(self.client)
        independent_client = Client(enforce_csrf_checks=True)
        independent_key = self.sign_in(independent_client)
        self.assertNotEqual(key, independent_key)

        response = self.client.post(
            "/logout/", **self.csrf_headers(self.client),
        )

        self.assertRedirects(response, "/login/", fetch_redirect_response=False)
        self.assertFalse(Session.objects.filter(session_key=key).exists())
        self.assertTrue(Session.objects.filter(session_key=independent_key).exists())
        self.assertNotIn(SESSION_KEY, self.client.session)
        response = independent_client.get(READ_URL, secure=True)
        self.assertContains(response, self.task.title)
        for method, url in (("get", READ_URL), ("post", WRITE_URL)):
            with self.subTest(method=method):
                replay = self.replay_client(key)
                response = getattr(replay, method)(
                    url,
                    {"title": "Replay attempt"},
                    **self.csrf_headers(replay),
                )
                self.assertRedirects(
                    response, "/login/", fetch_redirect_response=False,
                )
                self.task.refresh_from_db()
                self.assertEqual(self.task.title, "Private session contract task")
        response = self.client.get("/login/", secure=True)
        self.assertEqual(response.status_code, 200)

    def test_logout_rejects_non_post_methods_without_invalidating_session(self):
        key = self.sign_in(self.client)
        original_deadline = Session.objects.get(session_key=key).expire_date

        for method in ("get", "head", "options", "put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    "/logout/", **self.csrf_headers(self.client),
                )

                self.assertEqual(response.status_code, 405)
                stored_session = Session.objects.get(session_key=key)
                self.assertEqual(stored_session.expire_date, original_deadline)
                self.assertEqual(
                    stored_session.get_decoded()[SESSION_KEY], str(self.user.pk),
                )
                response = self.client.get(READ_URL, secure=True)
                self.assertContains(response, self.task.title)

    def test_logout_without_valid_csrf_preserves_authenticated_session(self):
        key = self.sign_in(self.client)

        for token in (None, "invalid"):
            with self.subTest(token=token):
                headers = self.csrf_headers(self.client)
                if token is None:
                    del headers["HTTP_X_CSRFTOKEN"]
                else:
                    headers["HTTP_X_CSRFTOKEN"] = token
                response = self.client.post("/logout/", **headers)

                self.assertEqual(response.status_code, 403)
                self.assertTrue(Session.objects.filter(session_key=key).exists())
                response = self.client.get(READ_URL, secure=True)
                self.assertContains(response, self.task.title)

    def test_logout_redirects_invalid_sessions_that_pass_csrf_checks(self):
        for state in ("missing", "unknown", "expired", "invalidated"):
            for method in ("get", "post"):
                with self.subTest(state=state, method=method):
                    client = self.client_in_state(state)
                    response = getattr(client, method)(
                        "/logout/", **self.csrf_headers(client),
                    )

                    self.assertRedirects(
                        response, "/login/", fetch_redirect_response=False,
                    )
                    self.task.refresh_from_db()
                    self.assertEqual(self.task.title, "Private session contract task")

    def test_task_pages_offer_logout_without_changing_session_or_tasks(self):
        key = self.sign_in(self.client)
        original_tasks = list(Task.objects.order_by("pk").values())
        self.clock.return_value = self.started_at + timedelta(minutes=10)
        routes = (
            ("get", reverse("tasks:task_list"), {}),
            ("get", reverse("tasks:task_detail", args=[self.task.pk]), {}),
            ("get", reverse("tasks:task_create"), {}),
            ("get", reverse("tasks:task_rename", args=[self.task.pk]), {}),
            ("get", reverse("tasks:task_delete", args=[self.task.pk]), {}),
            ("post", reverse("tasks:task_create"), {"title": ""}),
            ("post", reverse("tasks:task_rename", args=[self.task.pk]), {"title": ""}),
        )

        for method, url, data in routes:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(
                    url, data, **self.csrf_headers(self.client),
                )

                self.assert_logout_form(response)
                self.assertEqual(
                    self.client.cookies[settings.SESSION_COOKIE_NAME].value, key,
                )
                stored = Session.objects.get(session_key=key)
                self.assertEqual(stored.expire_date, self.deadline)
                self.assertEqual(stored.get_decoded()[SESSION_KEY], str(self.user.pk))
                self.assertEqual(
                    list(Task.objects.order_by("pk").values()), original_tasks,
                )

        Task.objects.filter(owner=self.user).delete()
        response = self.client.get(reverse("tasks:task_list"), secure=True)
        self.assertContains(response, "No tasks available.")
        self.assert_logout_form(response)

    def test_rendered_logout_form_enforces_csrf_then_invalidates_real_task_access(self):
        response = self.client.get(reverse("login"), secure=True)
        self.assertNotContains(response, "Sign out")
        key = self.sign_in(self.client)
        original_tasks = list(Task.objects.order_by("pk").values())
        response = self.client.get(reverse("tasks:task_list"), secure=True)
        form_data = self.assert_logout_form(response)

        for token in (None, "invalid"):
            with self.subTest(token=token):
                data = {} if token is None else {"csrfmiddlewaretoken": token}
                response = self.client.post(
                    reverse("logout"),
                    data,
                    secure=True,
                    HTTP_REFERER="https://testserver/tasks/",
                )

                self.assertEqual(response.status_code, 403)
                self.assertTrue(Session.objects.filter(session_key=key).exists())
                response = self.client.get(reverse("tasks:task_list"), secure=True)
                self.assertContains(response, self.task.title)

        response = self.client.post(
            reverse("logout"),
            form_data,
            secure=True,
            HTTP_REFERER="https://testserver/tasks/",
            follow=True,
        )

        self.assertEqual(response.redirect_chain, [("/login/", 302)])
        self.assertContains(response, "Sign in")
        self.assertNotContains(response, "Sign out")
        self.assertFalse(Session.objects.filter(session_key=key).exists())
        response = self.client.get(reverse("tasks:task_list"), secure=True)
        self.assertRedirects(response, "/login/", fetch_redirect_response=False)
        for method, url, data in (
            ("get", reverse("tasks:task_detail", args=[self.task.pk]), {}),
            ("post", reverse("tasks:task_create"), {"title": "Replay creation"}),
            ("post", reverse("tasks:task_rename", args=[self.task.pk]),
             {"title": "Replay rename"}),
            ("post", reverse("tasks:task_status", args=[self.task.pk]),
             {"status": "Done"}),
            ("post", reverse("tasks:task_delete", args=[self.task.pk]), {}),
        ):
            with self.subTest(method=method, url=url):
                replay = self.replay_client(key)
                response = getattr(replay, method)(
                    url, data, **self.csrf_headers(replay),
                )

                self.assertRedirects(response, "/login/", fetch_redirect_response=False)
                self.assertEqual(
                    list(Task.objects.order_by("pk").values()), original_tasks,
                )

        self.sign_in(self.client)
        response = self.client.get(reverse("tasks:task_list"), secure=True)
        self.assertContains(response, self.task.title)
        self.assertEqual(list(Task.objects.order_by("pk").values()), original_tasks)

    def test_real_task_form_expires_without_writing_or_replaying_after_login(self):
        self.sign_in(self.client)
        url = reverse("tasks:task_rename", args=[self.task.pk])
        self.clock.return_value = self.deadline - timedelta(microseconds=1)
        response = self.client.get(url, secure=True)
        form_data = self.assert_logout_form(response)
        form_data["title"] = "Stale real task rename"
        self.clock.return_value = self.deadline

        response = self.client.post(
            url,
            form_data,
            secure=True,
            HTTP_REFERER=f"https://testserver{url}",
        )

        self.assertRedirects(response, "/login/", fetch_redirect_response=False)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Private session contract task")
        self.sign_in(self.client)
        response = self.client.get(reverse("tasks:task_list"), secure=True)
        self.assertContains(response, self.task.title)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Private session contract task")
