from django.urls import path

from . import views

app_name = "listings"
urlpatterns = [
    path("", views.browse, name="browse"),
    path("zones/<str:level>.json", views.zones_json, name="zones"),
    path("compare/", views.compare, name="compare"),
    path("map/", views.listing_map, name="map"),
    path("agents/", views.directory, name="directory"),
    path("<uuid:public_id>/compare/", views.compare_toggle, name="compare_toggle"),
    path("<uuid:public_id>/save/", views.favourite, name="favourite"),
    path("photo/<int:pk>/", views.photo, name="photo"),
    path("verification/<int:pk>/<str:which>/", views.verify_file, name="verify_file"),
    path("<uuid:public_id>/", views.detail, name="detail"),
]
