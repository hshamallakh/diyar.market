from django.urls import path

from apps.feedback import views as fbv

from . import views

app_name = "siteadmin"
urlpatterns = [
    path("", views.overview, name="overview"),
    path("site/", views.general, name="general"),
    path("pause/", views.toggle_pause, name="pause"),
    path("email/", views.email, name="email"),
    path("sms/", views.sms_settings, name="sms"),
    path("app/", views.app_settings, name="app"),
    path("users/", views.users, name="users"),
    path("users/<int:pk>/", views.user_action, name="user_action"),
    path("jobs/", views.jobs, name="jobs"),
    path("feedback/", fbv.console, name="feedback"),
    path("listings/", views.listings, name="listings"),
    path("verifications/", views.verifications, name="verifications"),
    path("solicitors/", views.solicitors, name="solicitors"),
    path("guide/", views.guide, name="guide"),
    path("site/google-test/", views.google_test, name="google_test"),
    path("email/preview/", views.email_preview, name="email_preview"),
    path("appearance/", views.appearance, name="appearance"),
    path("appearance/photos/search/", views.photo_search, name="photo_search"),
    path("appearance/photos/pick/", views.photo_pick, name="photo_pick"),
    path("appearance/photos/fill/", views.photo_fill, name="photo_fill"),
    path("appearance/photos/<int:pk>/original/", views.photo_original, name="photo_original"),
    path("appearance/photos/<int:pk>/crop/", views.photo_crop, name="photo_crop"),
    path("feedback/<int:pk>/", fbv.console_reply, name="feedback_reply"),
    path("zones/", views.zones, name="zones"),
    path("zones/data.json", views.zones_data, name="zones_data"),
    path("zones/save/", views.zone_save, name="zone_save"),
]
