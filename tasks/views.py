from datetime import timedelta

from django.contrib.auth import logout, get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from .forms import SignInForm, TaskForm
from .models import Task


@require_safe
def home(request: HttpRequest) -> HttpResponse:
    return redirect("tasks:task_list" if request.user.is_authenticated else "login")


@method_decorator(require_http_methods(["GET", "POST"]), name="dispatch")
class SignInView(LoginView):
    template_name = "tasks/login.html"
    authentication_form = SignInForm
    redirect_authenticated_user = True

    def get_success_url(self) -> str:
        return "/tasks/"

    def form_valid(self, form: AuthenticationForm) -> HttpResponse:
        response = super().form_valid(form)
        self.request.session.set_expiry(timezone.now() + timedelta(minutes=30))
        return response


@login_required(login_url="/login/", redirect_field_name=None)
@require_POST
def sign_out(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("login")


@login_required(login_url="/login/", redirect_field_name=None)
@require_safe
def task_list(request):
    tasks = Task.objects.filter(
        owner=request.user
    ).order_by("id")

    return render(
        request,
        "tasks/task_list.html",
        {"tasks": tasks}
    )


@login_required(login_url="/login/", redirect_field_name=None)
@require_safe
def task_detail(request, task_id):
    task = get_object_or_404(
        Task,
        id=task_id,
        owner=request.user
    )

    return render(
        request,
        "tasks/task_detail.html",
        {"task": task}
    )


@login_required(login_url="/login/", redirect_field_name=None)
@require_http_methods(["GET", "POST"])
def task_create(request):
    if request.method == "POST":
        form = TaskForm(request.POST)

        if form.is_valid():
            task = form.save(commit=False)
            task.owner = request.user
            task.save()

            return redirect("tasks:task_list")
    else:
        form = TaskForm()

    return render(
        request,
        "tasks/task_form.html",
        {"form": form}
    )


@login_required(login_url="/login/", redirect_field_name=None)
@require_http_methods(["GET", "POST"])
def task_rename(request, task_id):
    task = get_object_or_404(
        Task,
        id=task_id,
        owner=request.user
    )

    if request.method == "POST":
        form = TaskForm(request.POST, instance=task)

        if form.is_valid():
            form.save()
            return redirect("tasks:task_detail", task_id=task.id)
    else:
        form = TaskForm(instance=task)

    return render(
        request,
        "tasks/task_form.html",
        {"form": form}
    )


@login_required(login_url="/login/", redirect_field_name=None)
@require_POST
def task_status(request, task_id):
    task = get_object_or_404(
        Task,
        id=task_id,
        owner=request.user
    )

    status = request.POST.get("status")

    if status not in Task.Status.values:
        return HttpResponseBadRequest("Invalid task status.")

    task.status = status
    task.save(update_fields=["status"])

    return redirect("tasks:task_detail", task_id=task.id)


@login_required(login_url="/login/", redirect_field_name=None)
@require_http_methods(["GET", "POST"])
def task_delete(request, task_id):
    task = get_object_or_404(
        Task,
        id=task_id,
        owner=request.user
    )

    if request.method == "POST":
        task.delete()
        return redirect("tasks:task_list")

    return render(
        request,
        "tasks/task_confirm_delete.html",
        {"task": task}
    )

@login_required(login_url="/login/", redirect_field_name=None)
@permission_required("tasks.view_account_directory", raise_exception=True)
@require_safe
def account_directory(request):
    users = get_user_model().objects.order_by("username")
    accounts = []

    for user in users:
        if user.groups.filter(name="Administrator").exists():
            role = "Administrator"
        else:
            role = "Standard User"

        accounts.append({
            "username": user.username,
            "role": role,
        })

    return render(
        request,
        "tasks/account_directory.html",
        {"accounts": accounts}
    )
