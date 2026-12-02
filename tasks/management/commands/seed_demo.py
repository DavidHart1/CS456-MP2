from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction

from tasks.models import DemoInitialization, Task


class Command(BaseCommand):
    help = "Initialize the local coursework demo once, without resetting saved data."

    def handle(self, *args, **options):
        User = get_user_model()

        try:
            with transaction.atomic():
                _, created = DemoInitialization.objects.get_or_create(key="demo")
                if not created:
                    self.stdout.write("Demo already initialized; no changes made.")
                    return

                password = settings.DEMO_PASSWORD
                if not password:
                    raise CommandError(
                        "Set DJANGO_DEMO_PASSWORD before first demo initialization."
                    )

                administrator_group = Group.objects.get(name="Administrator")
                for username in ("user1", "user2", "admin"):
                    user = User.objects.create_user(
                        username=username,
                        password=password,
                    )
                    if username == "admin":
                        user.groups.add(administrator_group)
                    else:
                        Task.objects.create(
                            owner=user,
                            title=f"{username}'s sample task",
                        )
        except (DatabaseError, Group.DoesNotExist) as exc:
            raise CommandError(
                f"Demo initialization failed: {exc}. "
                "Apply migrations and resolve any conflicting demo usernames "
                "before retrying; existing accounts will not be overwritten."
            ) from exc

        self.stdout.write(self.style.SUCCESS("Local demo initialized."))
