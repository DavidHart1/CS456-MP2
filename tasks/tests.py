from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from .models import Task

User = get_user_model()


class TaskModelTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            password="test-password"
        )

    def test_task_owner(self):
        task = Task.objects.create(
            owner=self.user,
            title="Test task"
        )

        task.refresh_from_db()
        self.assertEqual(task.owner, self.user)

    def test_default_status(self):
        task = Task.objects.create(
            owner=self.user,
            title="Test task"
        )

        self.assertEqual(task.status, Task.Status.OPEN)

    def test_maximum_title_length(self):
        task = Task(
            owner=self.user,
            title="A" * 1024
        )

        task.full_clean()
        task.save()
        task.refresh_from_db()

        self.assertEqual(len(task.title), 1024)


class DirectoryPermissionTests(TestCase):

    def test_administrator_permission(self):
        user = User.objects.create_user(
            username="testadmin",
            password="test-password"
        )

        group = Group.objects.get(name="Administrator")
        user.groups.add(group)

        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(
            user.has_perm("tasks.view_account_directory")
        )

    def test_standard_user_permission(self):
        user = User.objects.create_user(
            username="standarduser",
            password="test-password"
        )

        self.assertFalse(
            user.has_perm("tasks.view_account_directory")
        )
