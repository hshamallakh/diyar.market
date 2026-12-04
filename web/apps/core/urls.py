from django.urls import path

from apps.properties.views import booklet_public, brochure_photo, brochure_public

from . import views

app_name = "core"
urlpatterns = [
    path("", views.landing, name="landing"),
    path("healthz", views.health, name="health"),
    path(".well-known/assetlinks.json", views.assetlinks, name="assetlinks"),
    path("privacy/", views.privacy, name="privacy"),
    path("delete-account/", views.delete_info, name="delete_info"),
    path("view/<str:mode>/", views.set_view, name="set_view"),
    path("menu/", views.menu, name="menu"),
    path("site-image/<int:pk>/", views.site_image, name="site_image"),
    path("photo-credits/", views.credits, name="credits"),
    path("badge/<int:pk>/", views.badge, name="badge"),
    path("b/<str:token>/", brochure_public, name="brochure"),
    path("b/<str:token>/photo/<int:doc>/", brochure_photo, name="brochure_photo"),
    path("b/<str:token>/booklet/", booklet_public, name="booklet"),
]
