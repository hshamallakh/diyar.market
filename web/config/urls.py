from django.conf import settings
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = settings.APP_NAME
admin.site.site_title = settings.APP_NAME
admin.site.index_title = "Database tables"
from django.contrib.sites.models import Site  # noqa: E402  (managed automatically — hidden)
admin.site.unregister(Site)
# No separate password-only door: /admin/ uses the site's own sign-in (with its second step).
from django.contrib.admin.views.decorators import staff_member_required  # noqa: E402

admin.site.login = staff_member_required(admin.site.login, login_url=settings.LOGIN_URL)

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("api/v1/", include("apps.api.urls")),
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("me/", include("apps.accounts.urls")),
    path("console/", include("apps.siteadmin.urls")),
    path("messages/", include("apps.deals.urls")),
    path("requests/", include("apps.wanted.urls")),
    path("feedback/", include("apps.feedback.urls")),
    path("guide/", include("apps.guide.urls")),
    path("solicitors/", include("apps.legal.urls")),
    path("app/", include("apps.properties.urls")),
    path("listings/", include("apps.listings.urls")),
    path("", include("apps.core.urls")),
]
