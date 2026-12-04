from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    path("", views.profile, name="profile"),
    path("preferences/", views.preferences, name="preferences"),
    path("notifications/", views.notifications, name="notifications"),
    path("security/", views.security, name="security"),
    path("sms-verify/", views.sms_verify, name="sms_verify"),
    path("code-by-text/", views.code_by_sms, name="code_by_sms"),
    path("verify/", views.verify, name="verify"),
    path("bank-accounts/", views.bank_accounts, name="accounts"),
    path("data/", views.data, name="data"),
    path("data/export.zip", views.export_zip, name="export_zip"),
    path("data/export.xlsx", views.export_xlsx, name="export_xlsx"),
    path("delete/", views.delete_account, name="delete"),
    path("theme/", views.set_theme, name="theme"),
    path("currency/", views.set_currency, name="currency"),
    path("language/", views.set_language, name="language"),
]
