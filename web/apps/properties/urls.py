from django.urls import path

from . import views

app_name = "properties"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("schedule/", views.schedule, name="schedule"),
    path("payments/bulk/", views.payments_bulk, name="payments_bulk"),
    path("payment/new/", views.payment_edit, name="payment_new"),
    path("payment/<int:pk>/", views.payment_edit, name="payment_edit"),
    path("payment/<int:pk>/inline/", views.payment_inline, name="payment_inline"),
    path("payment/<int:pk>/receipts/", views.receipt_upload, name="receipt_upload"),
    path("types/add/", views.add_type, name="add_type"),
    path("combine/", views.toggle_combine, name="toggle_combine"),
    path("reorder/", views.reorder, name="reorder"),
    path("development/<str:dev>/", views.group, name="group"),
    path("new/", views.property_new, name="property_new"),
    path("p/<int:pk>/", views.property_tab, name="property"),
    path("p/<int:pk>/copy/", views.property_copy, name="copy"),
    path("p/<int:pk>/brochure/", views.brochure, name="brochure"),
    path("p/<int:pk>/booklet/", views.booklet, name="booklet"),
    path("p/<int:pk>/delete/", views.property_delete, name="delete"),
    path("p/<int:pk>/nearby/<str:cat>/", views.nearby, name="nearby"),
    path("p/<int:pk>/pexels/", views.pexels_search, name="pexels_search"),
    path("p/<int:pk>/<str:tab>/", views.property_tab, name="tab"),
    path("shared/<int:pk>/", views.shared_view, name="shared"),
    path("shared/<int:pk>/file/<int:doc>/", views.shared_file, name="shared_file"),
    path("file/<int:pk>/", views.document_file, name="file"),
    path("file/<int:pk>/delete/", views.document_delete, name="file_delete"),
    path("tax/", views.tax_calculator, name="tax"),
    path("report/", views.report, name="report"),
]
