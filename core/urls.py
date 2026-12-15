from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from core.views import Index

urlpatterns = [
    path("", Index.as_view(), name="index"),
    path("login/", include("apps.acceso.urls")),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("cartografia/", include("apps.cartografia.urls")),
]

handler404 = "core.views.handler404"
