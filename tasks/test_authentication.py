from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.sessions.models import Session
from django.test import Client, TestCase
from django.utils import timezone

from .models import Task

User = get_user_model()


class RootRouteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="root-route-user",
            password="root-route-test-password",
        )
        cls.task = Task.objects.create(owner=cls.user, title="Root route task")

    def test_anonymous_root_redirects_to_login_and_ignores_next(self):
        for method in ("get", "head"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    "/?next=https://example.invalid/", secure=True,
                )

                self.assertRedirects(
                    response, "/login/", fetch_redirect_response=False,
                )
                self.assertFalse(Session.objects.exists())

    def test_authenticated_root_preserves_identity_session_and_deadline(self):
        self.client.force_login(self.user)
        session = self.client.session
        deadline = timezone.now() + timedelta(minutes=10)
        session.set_expiry(deadline)
        session.save()
        key = session.session_key

        for method in ("get", "head"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    "/?next=/accounts/", secure=True,
                )

                self.assertRedirects(
                    response, "/tasks/", fetch_redirect_response=False,
                )
                self.assertEqual(
                    self.client.cookies[settings.SESSION_COOKIE_NAME].value, key,
                )
                stored = Session.objects.get(session_key=key)
                self.assertEqual(stored.get_decoded()[SESSION_KEY], str(self.user.pk))
                self.assertEqual(stored.expire_date, deadline)

    def test_invalid_root_sessions_redirect_to_login(self):
        for state in ("unknown", "expired", "invalidated"):
            for method in ("get", "head"):
                with self.subTest(state=state, method=method):
                    client = Client()
                    client.force_login(self.user)
                    key = client.cookies[settings.SESSION_COOKIE_NAME].value
                    if state == "unknown":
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

                    response = getattr(client, method)("/", secure=True)

                    self.assertRedirects(
                        response, "/login/", fetch_redirect_response=False,
                    )

    def test_unsupported_root_methods_preserve_session_and_task_data(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.get("/tasks/new/", secure=True)
        self.assertEqual(response.status_code, 200)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        key = client.cookies[settings.SESSION_COOKIE_NAME].value
        stored = Session.objects.get(session_key=key)
        original_session = stored.get_decoded()
        original_deadline = stored.expire_date
        original_tasks = list(Task.objects.order_by("pk").values())

        for method in ("post", "put", "patch", "delete", "options"):
            with self.subTest(method=method):
                response = getattr(client, method)(
                    "/",
                    secure=True,
                    HTTP_X_CSRFTOKEN=token,
                    HTTP_REFERER="https://testserver/",
                )

                self.assertEqual(response.status_code, 405)
                self.assertEqual(
                    client.cookies[settings.SESSION_COOKIE_NAME].value, key,
                )
                stored.refresh_from_db()
                self.assertEqual(stored.get_decoded(), original_session)
                self.assertEqual(stored.expire_date, original_deadline)
                self.assertEqual(
                    list(Task.objects.order_by("pk").values()), original_tasks,
                )


class SignInTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "  literal-password-456!  "
        cls.user = User.objects.create_user(
            username="signin-user",
            password=cls.password,
        )
        cls.other_user = User.objects.create_user(
            username="other-user",
            password="other-password-456!",
        )
        User.objects.create_user(
            username="inactive-user",
            password=cls.password,
            is_active=False,
        )

    def test_anonymous_get_renders_login_form_without_authenticating(self):
        response = self.client.get("/login/", secure=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertContains(response, 'type="password"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_valid_active_credentials_create_authenticated_database_session(self):
        response = self.client.post(
            "/login/",
            {"username": self.user.username, "password": self.password},
            secure=True,
        )

        self.assertRedirects(response, "/tasks/", fetch_redirect_response=False)
        session_key = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        stored_session = Session.objects.get(session_key=session_key)
        self.assertEqual(
            stored_session.get_decoded()[SESSION_KEY],
            str(self.user.pk),
        )

    def test_login_uses_shared_shell_and_associates_generic_errors(self):
        response = self.client.post(
            "/login/",
            {"username": self.user.username, "password": "not-the-password"},
            secure=True,
        )
        self.assertTemplateUsed(response, "tasks/base.html")
        self.assertContains(response, 'href="/static/tasks/app.css"')
        self.assertContains(response, 'aria-describedby="form-errors"')
        self.assertContains(response, 'id="form-errors"', count=1)
        self.assertContains(response, '<label for="id_username"', count=1)
        self.assertContains(response, '<label for="id_password"', count=1)
        self.assertNotContains(response, "not-the-password")
        self.assertNotContains(response, 'aria-label="Account"')
        self.assertNotContains(response, "<script")

    def test_successful_login_opens_only_the_authenticated_users_tasks(self):
        own_task = Task.objects.create(owner=self.user, title="Signed-in user's task")
        other_task = Task.objects.create(
            owner=self.other_user, title="Another user's private task",
        )
        client = Client(enforce_csrf_checks=True)
        response = client.get("/login/", secure=True)
        self.assertEqual(response.status_code, 200)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value

        response = client.post(
            "/login/",
            {
                "username": self.user.username,
                "password": self.password,
                "csrfmiddlewaretoken": token,
            },
            secure=True,
            HTTP_REFERER="https://testserver/login/",
            follow=True,
        )

        self.assertRedirects(response, "/tasks/")
        self.assertTemplateUsed(response, "tasks/task_list.html")
        self.assertContains(response, own_task.title, html=True)
        self.assertNotContains(response, other_task.title, html=True)

    def test_invalid_credentials_show_same_generic_error_without_authenticating(self):
        expected_errors = None
        for username, password in (
            ("unknown-user", self.password),
            (self.user.username, "wrong-password"),
            ("inactive-user", self.password),
        ):
            with self.subTest(username=username):
                client = Client()
                response = client.post(
                    "/login/",
                    {"username": username, "password": password},
                    secure=True,
                )

                self.assertEqual(response.status_code, 200)
                self.assertNotIn(SESSION_KEY, client.session)
                visible_errors = list(response.context["form"].non_field_errors())
                self.assertTrue(visible_errors)
                for error in visible_errors:
                    self.assertContains(response, error)
                self.assertNotContains(response, self.password)
                if expected_errors is None:
                    expected_errors = visible_errors
                else:
                    self.assertEqual(visible_errors, expected_errors)

    def test_login_sets_secure_httponly_samesite_session_cookie(self):
        response = self.client.post(
            "/login/",
            {"username": self.user.username, "password": self.password},
            secure=True,
        )

        self.assertRedirects(response, "/tasks/", fetch_redirect_response=False)
        cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")

    def test_missing_or_blank_credentials_do_not_authenticate(self):
        for credentials in (
            {},
            {"username": "", "password": self.password},
            {"username": self.user.username, "password": ""},
        ):
            with self.subTest(fields=tuple(credentials)):
                client = Client()
                response = client.post("/login/", credentials, secure=True)

                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertNotIn(SESSION_KEY, client.session)

    def test_password_whitespace_is_not_trimmed(self):
        response = self.client.post(
            "/login/",
            {
                "username": self.user.username,
                "password": self.password.strip(),
            },
            secure=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_login_rotates_and_retires_existing_anonymous_session(self):
        session = self.client.session
        session["anonymous_marker"] = "before-login"
        session.save()
        old_key = session.session_key
        self.assertTrue(Session.objects.filter(session_key=old_key).exists())

        response = self.client.post(
            "/login/",
            {"username": self.user.username, "password": self.password},
            secure=True,
        )

        self.assertRedirects(response, "/tasks/", fetch_redirect_response=False)
        self.assertNotEqual(self.client.session.session_key, old_key)
        self.assertEqual(self.client.session[SESSION_KEY], str(self.user.pk))
        self.assertFalse(Session.objects.filter(session_key=old_key).exists())

        replay_client = Client()
        replay_client.cookies[settings.SESSION_COOKIE_NAME] = old_key
        replay_response = replay_client.get("/login/", secure=True)
        self.assertEqual(replay_response.status_code, 200)
        self.assertNotIn(SESSION_KEY, replay_client.session)

    def test_authenticated_revisits_preserve_identity_session_and_deadline(self):
        for method, credentials in (
            ("get", {}),
            ("post", {
                "username": self.other_user.username,
                "password": "other-password-456!",
            }),
            ("post", {"username": "unknown-user", "password": "wrong"}),
        ):
            with self.subTest(method=method, username=credentials.get("username")):
                client = Client()
                client.force_login(self.user)
                session = client.session
                session.set_expiry(timezone.now() + timedelta(minutes=10))
                session.save()
                original_key = session.session_key
                original_deadline = Session.objects.get(
                    session_key=original_key,
                ).expire_date
                response = getattr(client, method)(
                    "/login/", credentials, secure=True,
                )

                self.assertRedirects(
                    response, "/tasks/", fetch_redirect_response=False,
                )
                self.assertEqual(client.session[SESSION_KEY], str(self.user.pk))
                self.assertEqual(client.session.session_key, original_key)
                self.assertEqual(
                    Session.objects.get(session_key=original_key).expire_date,
                    original_deadline,
                )

    def test_login_always_redirects_to_task_list_not_supplied_next_target(self):
        for target in ("https://example.invalid/", "/accounts/"):
            with self.subTest(target=target):
                client = Client()
                response = client.post(
                    "/login/",
                    {
                        "username": self.user.username,
                        "password": self.password,
                        "next": target,
                    },
                    secure=True,
                )

                self.assertRedirects(
                    response, "/tasks/", fetch_redirect_response=False,
                )

    def test_login_ignores_next_query_parameter(self):
        for target in ("https://example.invalid/", "/accounts/"):
            with self.subTest(target=target):
                client = Client()
                response = client.post(
                    "/login/?" + urlencode({"next": target}),
                    {"username": self.user.username, "password": self.password},
                    secure=True,
                )

                self.assertRedirects(
                    response, "/tasks/", fetch_redirect_response=False,
                )

    def test_missing_or_invalid_csrf_token_rejects_valid_credentials(self):
        for token in (None, "invalid"):
            with self.subTest(token=token):
                client = Client(enforce_csrf_checks=True)
                response = client.get("/login/", secure=True)
                self.assertEqual(response.status_code, 200)
                credentials = {
                    "username": self.user.username,
                    "password": self.password,
                }
                if token is not None:
                    credentials["csrfmiddlewaretoken"] = token

                response = client.post(
                    "/login/",
                    credentials,
                    secure=True,
                    HTTP_REFERER="https://testserver/login/",
                )

                self.assertEqual(response.status_code, 403)
                self.assertNotIn(SESSION_KEY, client.session)

    def test_valid_csrf_token_allows_login(self):
        client = Client(enforce_csrf_checks=True)
        response = client.get("/login/", secure=True)
        self.assertEqual(response.status_code, 200)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value

        response = client.post(
            "/login/",
            {
                "username": self.user.username,
                "password": self.password,
                "csrfmiddlewaretoken": token,
            },
            secure=True,
            HTTP_REFERER="https://testserver/login/",
        )

        self.assertRedirects(response, "/tasks/", fetch_redirect_response=False)
        self.assertEqual(client.session[SESSION_KEY], str(self.user.pk))

    def test_unsupported_mutation_methods_do_not_authenticate(self):
        for method in ("put", "patch", "delete"):
            with self.subTest(method=method):
                client = Client(enforce_csrf_checks=True)
                response = client.get("/login/", secure=True)
                self.assertEqual(response.status_code, 200)
                token = client.cookies[settings.CSRF_COOKIE_NAME].value

                response = getattr(client, method)(
                    "/login/",
                    {"username": self.user.username, "password": self.password},
                    secure=True,
                    HTTP_X_CSRFTOKEN=token,
                    HTTP_REFERER="https://testserver/login/",
                )

                self.assertEqual(response.status_code, 405)
                self.assertNotIn(SESSION_KEY, client.session)

    def test_authenticated_unsupported_methods_preserve_session_and_return_405(self):
        self.client.force_login(self.user)
        original_key = self.client.session.session_key

        for method in ("put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)("/login/", secure=True)

                self.assertEqual(response.status_code, 405)
                self.assertEqual(self.client.session[SESSION_KEY], str(self.user.pk))
                self.assertEqual(self.client.session.session_key, original_key)
