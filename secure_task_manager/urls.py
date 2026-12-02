from django.urls import path

from tasks.views import SignInView

urlpatterns = [
    path('login/', SignInView.as_view(), name='login'),
]
