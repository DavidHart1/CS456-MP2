from django.urls import path
from . import views

app_name = "tasks"

urlpatterns = [
    path("", views.task_list, name="task_list"),
    path("create/", views.task_create, name="task_create"),
    path("<int:task_id>/", views.task_detail, name="task_detail"),
    path("<int:task_id>/rename/", views.task_rename, name="task_rename"),
    path("<int:task_id>/complete/", views.task_complete, name="task_complete"),
    path("<int:task_id>/reopen/", views.task_reopen, name="task_reopen"),
    path("<int:task_id>/delete/", views.task_delete, name="task_delete"),
]
