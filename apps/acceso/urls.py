from django.urls import path

from . import views

urlpatterns = [
    path("", views.solicitar_acceso, name="login"),
    path("enviado/", views.enlace_enviado, name="magic_link_sent"),
    path("enlace/", views.confirmar_enlace, name="magic_link_confirm"),
    path("enlace/entrar/", views.canjear_enlace, name="magic_link_redeem"),
]
