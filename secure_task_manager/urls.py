from django.urls import path

from tasks.views import SignInView, sign_out

urlpatterns = [
    path('login/', SignInView.as_view(), name='login'),
    path('logout/', sign_out, name='logout'),
]
