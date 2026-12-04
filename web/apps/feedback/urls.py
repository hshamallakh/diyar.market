from django.urls import path

from . import views

app_name = "feedback"
urlpatterns = [
    path("", views.index, name="index"),
    path("<int:pk>/vote/", views.vote, name="vote"),
]
