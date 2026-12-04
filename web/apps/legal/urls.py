from django.urls import path

from . import views

app_name = "legal"
urlpatterns = [
    path("", views.index, name="index"),
    path("mine/", views.mine, name="mine"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/request/", views.new_request, name="request"),
    path("report/<int:pk>/", views.report, name="report"),
    path("r/<str:token>/", views.portal, name="portal"),
    path("r/<str:token>/doc/<int:doc>/", views.portal_doc, name="portal_doc"),
]
