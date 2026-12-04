from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountDirectoryTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="directory_user",
            password="test-password",
        )

        cls.admin = User.objects.create_user(
            username="directory_admin",
            password="test-password",
        )

        group = Group.objects.get(name="Administrator")
        cls.admin.groups.add(group)

    def test_anonymous_access(self):
        response = self.client.get(
            reverse("account_directory")
        )

        self.assertRedirects(response, "/login/")

    def test_standard_user_denied(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("account_directory")
        )

        self.assertEqual(response.status_code, 403)

    def test_administrator_access(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("account_directory")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "directory_user")
        self.assertContains(response, "directory_admin")
        self.assertContains(response, "Standard User")
        self.assertContains(response, "Administrator")
        self.assertTemplateUsed(response, "tasks/base.html")
        self.assertContains(response, 'scope="col"', count=2)
        self.assertContains(response, "<caption")
        self.assertContains(response, 'href="/static/tasks/app.css"')
        self.assertContains(response, "Sign out")

    def test_directory_is_read_only(self):
        self.client.force_login(self.admin)

        url = reverse("account_directory")

        for method in ["post", "put", "patch", "delete"]:
            response = getattr(self.client, method)(url)
            self.assertEqual(response.status_code, 405)

    def test_directory_navigation(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("tasks:task_list")
        )

        self.assertNotContains(response, 'href="/accounts/"')

        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("tasks:task_list")
        )

        self.assertContains(response, 'href="/accounts/"')

    def test_sensitive_information_not_displayed(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("account_directory")
        )

        self.assertNotContains(response, self.user.password)
        self.assertNotContains(response, self.admin.password)
