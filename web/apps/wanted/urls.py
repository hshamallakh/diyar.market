from django.urls import path

from . import views

app_name = "wanted"
urlpatterns = [
    path("", views.board, name="board"),
    path("new/", views.new, name="new"),
    path("mine/", views.mine, name="mine"),
    path("<int:pk>/offer/", views.offer, name="offer"),
    path("<int:pk>/status/", views.set_status, name="status"),
    path("console/", views.console, name="console"),
]
