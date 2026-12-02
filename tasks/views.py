from django.contrib.auth.views import LoginView
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_http_methods


@method_decorator(require_http_methods(["GET", "POST"]), name="dispatch")
class SignInView(LoginView):
    template_name = "tasks/login.html"
    redirect_authenticated_user = True

    def get_success_url(self) -> str:
        return "/tasks/"
