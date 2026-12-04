from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Task

User = get_user_model()


class TaskCRUDTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user1 = User.objects.create_user(
            username="crud_user1",
            password="test-password"
        )

        cls.user2 = User.objects.create_user(
            username="crud_user2",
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

    def test_list_own_tasks(self):
        response = self.client.get(
            reverse("tasks:task_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.task1.title)
        self.assertNotContains(response, self.task2.title)

    def test_view_own_task(self):
        response = self.client.get(
            reverse("tasks:task_detail", args=[self.task1.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.task1.title)

    def test_create_task(self):
        response = self.client.post(
            reverse("tasks:task_create"),
            {"title": "New Task"}
        )

        self.assertRedirects(
            response,
            reverse("tasks:task_list")
        )

        task = Task.objects.get(title="New Task")

        self.assertEqual(task.owner, self.user1)
        self.assertEqual(task.status, Task.Status.OPEN)

    def test_create_and_rename_forms_have_action_specific_labels(self):
        cases = [
            ("tasks:task_create", [], "Create Task", "Create Task"),
            ("tasks:task_rename", [self.task1.id], "Rename Task", "Save Changes"),
        ]
        for route, args, heading, submit in cases:
            with self.subTest(route=route):
                response = self.client.get(reverse(route, args=args))
                self.assertContains(
                    response, f'<h1 class="text-2xl font-bold">{heading}</h1>',
                    html=True,
                )
                self.assertContains(response, f">{submit}</button>")
                self.assertContains(response, "1 to 1,024 characters")
                self.assertContains(response, 'aria-describedby="id_title_helptext"')
                self.assertContains(response, '<label for="id_title"', count=1)

    def test_task_pages_share_accessible_shell_and_local_stylesheet(self):
        urls = [
            reverse("tasks:task_list"),
            reverse("tasks:task_create"),
            reverse("tasks:task_detail", args=[self.task1.id]),
            reverse("tasks:task_rename", args=[self.task1.id]),
            reverse("tasks:task_delete", args=[self.task1.id]),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertTemplateUsed(response, "tasks/base.html")
                self.assertContains(response, 'name="viewport"')
                self.assertContains(response, 'href="/static/tasks/app.css"')
                self.assertContains(response, 'id="main-content"', count=1)
                self.assertContains(response, 'href="#main-content"')
                self.assertContains(response, f">{self.user1.username}</span>")
                self.assertContains(response, "<h1 ", count=1)
                self.assertNotContains(response, "<script")

    def test_empty_list_keeps_creation_and_account_navigation(self):
        Task.objects.filter(owner=self.user1).delete()
        response = self.client.get(reverse("tasks:task_list"))
        self.assertContains(response, "No tasks available.")
        self.assertContains(response, "add your first task")
        self.assertContains(
            response, f'href="{reverse("tasks:task_create")}"', count=1,
        )
        self.assertContains(response, 'aria-label="Account"')
        self.assertContains(response, "Sign out")

    def test_delete_confirmation_explains_permanence_and_cancel_destination(self):
        response = self.client.get(
            reverse("tasks:task_delete", args=[self.task1.id]),
        )
        self.assertContains(response, self.task1.title)
        self.assertContains(response, "This action cannot be undone.")
        self.assertContains(
            response, f'href="{reverse("tasks:task_detail", args=[self.task1.id])}"',
        )
        self.assertTrue(Task.objects.filter(pk=self.task1.pk).exists())

    def test_rename_task(self):
        response = self.client.post(
            reverse("tasks:task_rename", args=[self.task1.id]),
            {"title": "Updated Task"}
        )

        self.assertEqual(response.status_code, 302)

        self.task1.refresh_from_db()
        self.assertEqual(self.task1.title, "Updated Task")

    def test_complete_task(self):
        original_title = self.task1.title

        response = self.client.post(
            reverse("tasks:task_status", args=[self.task1.id]),
            {"status": "Done"}
        )

        self.assertEqual(response.status_code, 302)

        self.task1.refresh_from_db()
        self.assertEqual(self.task1.status, Task.Status.DONE)
        self.assertEqual(self.task1.title, original_title)

    def test_reopen_task(self):
        self.task1.status = Task.Status.DONE
        self.task1.save()

        original_title = self.task1.title

        response = self.client.post(
            reverse("tasks:task_status", args=[self.task1.id]),
            {"status": "Open"}
        )

        self.assertEqual(response.status_code, 302)

        self.task1.refresh_from_db()
        self.assertEqual(self.task1.status, Task.Status.OPEN)
        self.assertEqual(self.task1.title, original_title)

    def test_delete_task(self):
        response = self.client.post(
            reverse("tasks:task_delete", args=[self.task1.id])
        )

        self.assertRedirects(
            response,
            reverse("tasks:task_list")
        )

        self.assertFalse(
            Task.objects.filter(id=self.task1.id).exists()
        )
