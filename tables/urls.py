from django.urls import path

from . import views

app_name = "tables"

urlpatterns = [
    path("t/<str:token>/", views.table_landing, name="landing"),
    path("staff/qr-sheet/", views.qr_sheet, name="qr_sheet"),
]