from django.urls import include, path

from tasks.views import SignInView, home, sign_out

urlpatterns = [
    path('', home, name='home'),
    path('login/', SignInView.as_view(), name='login'),
    path('logout/', sign_out, name='logout'),
    path("tasks/", include("tasks.urls")),
]
