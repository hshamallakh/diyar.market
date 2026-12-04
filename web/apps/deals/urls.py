from django.urls import path

from . import views

app_name = "deals"
urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("start/<uuid:public_id>/", views.start, name="start"),
    path("<int:pk>/", views.thread, name="thread"),
    path("<int:pk>/record/", views.record, name="record"),
]
