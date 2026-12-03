from django.urls import include, path

from tasks.views import SignInView, home

urlpatterns = [
    path('', home, name='home'),
    path('login/', SignInView.as_view(), name='login'),
    path("tasks/", include("tasks.urls")),
]
