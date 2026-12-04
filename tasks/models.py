from django.db import models

# Create your models here.
from django.conf import settings


class Task(models.Model):

    class Status(models.TextChoices):
        OPEN = "Open", "Open"
        DONE = "Done", "Done"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tasks"
    )

    title = models.CharField(max_length=1024)

    status = models.CharField(
        max_length=4,
        choices=Status.choices,
        default=Status.OPEN
    )

    class Meta:
        permissions = [
            ("view_account_directory", "Can view account directory"),
        ]

    def __str__(self):
        return self.title


class DemoInitialization(models.Model):
    key = models.CharField(max_length=32, primary_key=True)
