from django.db import migrations


def create_administrator_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ContentType = apps.get_model("contenttypes", "ContentType")

    db = schema_editor.connection.alias

    content_type, _ = ContentType.objects.using(db).get_or_create(
        app_label="tasks",
        model="task"
    )

    permission, _ = Permission.objects.using(db).get_or_create(
        content_type=content_type,
        codename="view_account_directory",
        defaults={"name": "Can view account directory"}
    )

    admin_group, _ = Group.objects.using(db).get_or_create(
        name="Administrator"
    )

    admin_group.permissions.add(permission)


class Migration(migrations.Migration):

    dependencies = [
        ("tasks", "0002_alter_task_options"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(
            create_administrator_group,
            migrations.RunPython.noop
        ),
    ]
