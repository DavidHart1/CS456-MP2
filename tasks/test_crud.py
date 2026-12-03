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
