from django.urls import path
from . import views

app_name = "tasks"

urlpatterns = [
    path("", views.task_list, name="task_list"),
    path("new/", views.task_create, name="task_create"),
    path("<int:task_id>/", views.task_detail, name="task_detail"),
    path("<int:task_id>/edit/", views.task_rename, name="task_rename"),
    path("<int:task_id>/status/", views.task_status, name="task_status"),
    path("<int:task_id>/delete/", views.task_delete, name="task_delete"),
]
