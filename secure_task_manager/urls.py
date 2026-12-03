from django.urls import path, include

from tasks.views import SignInView

urlpatterns = [
    path('login/', SignInView.as_view(), name='login'),
    path("tasks/", include("tasks.urls")),
]
