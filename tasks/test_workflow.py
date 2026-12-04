from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Task

User = get_user_model()


class TaskWorkflowTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="workflow_user",
            password="test-password",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_empty_task_list(self):
        response = self.client.get(
            reverse("tasks:task_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No tasks available.")
        self.assertContains(response, "Create New Task")

    def test_full_task_workflow(self):
        response = self.client.post(
            reverse("tasks:task_create"),
            {"title": "Original Task"},
        )
        self.assertEqual(response.status_code, 302)

        task = Task.objects.get(
            owner=self.user,
            title="Original Task",
        )
        self.assertEqual(task.status, Task.Status.OPEN)

        self.client.post(
            reverse("tasks:task_rename", args=[task.id]),
            {"title": "Updated Task"},
        )

        task.refresh_from_db()
        self.assertEqual(task.title, "Updated Task")
        self.assertEqual(task.status, Task.Status.OPEN)

        self.client.post(
            reverse("tasks:task_status", args=[task.id]),
            {"status": "Done"},
        )

        task.refresh_from_db()
        self.assertEqual(task.status, Task.Status.DONE)

        self.client.post(
            reverse("tasks:task_rename", args=[task.id]),
            {"title": "Completed Task"},
        )

        task.refresh_from_db()
        self.assertEqual(task.title, "Completed Task")
        self.assertEqual(task.status, Task.Status.DONE)

        second_task = Task.objects.create(
            owner=self.user,
            title="Task To Delete",
        )

        response = self.client.get(
            reverse("tasks:task_list")
        )

        self.assertContains(response, "Completed Task")
        self.assertContains(response, "Task To Delete")
        self.assertContains(response, "Open")
        self.assertContains(response, "Done")

        response = self.client.get(
            reverse("tasks:task_delete", args=[second_task.id])
        )

        self.assertContains(response, "Confirm Delete")
        self.assertContains(response, "Cancel")

        response = self.client.get(
            reverse("tasks:task_detail", args=[second_task.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Task.objects.filter(id=second_task.id).exists()
        )

        self.client.post(
            reverse("tasks:task_delete", args=[second_task.id])
        )

        self.assertFalse(
            Task.objects.filter(id=second_task.id).exists()
        )

        response = self.client.post(
            reverse("logout"), secure=True
        )
        self.assertRedirects(response, "/login/")

        response = self.client.post(
            reverse("login"),
            {
                "username": "workflow_user",
                "password": "test-password",
            },
            secure=True,
        )

        self.assertRedirects(response, "/tasks/")

        task.refresh_from_db()

        self.assertEqual(task.title, "Completed Task")
        self.assertEqual(task.status, Task.Status.DONE)

        response = self.client.get(
            reverse("tasks:task_list")
        )

        self.assertContains(response, "Completed Task")
        self.assertNotContains(response, "Task To Delete")
        self.assertFalse(
            Task.objects.filter(id=second_task.id).exists()
        )
