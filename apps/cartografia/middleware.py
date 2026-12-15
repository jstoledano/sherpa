from urllib.parse import urlencode

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect


class AdminOcultoMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ruta = request.path

        if (
            (ruta == "/admin" or ruta.startswith("/admin/"))
            and not ruta.startswith("/admin/login")
        ):
            usuario = request.user
            if not (
                usuario.is_authenticated
                and usuario.is_active
                and usuario.is_staff
            ):
                raise Http404

        return self.get_response(request)


class CartografiaLoginRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated:
            ruta = request.path
            media_pusinex = f"{settings.MEDIA_URL}pusinex/"

            if ruta.startswith("/cartografia/") or ruta.startswith(
                media_pusinex
            ):
                motivo = (
                    "sesion"
                    if request.COOKIES.get(settings.SESSION_COOKIE_NAME)
                    else "acceso"
                )
                query = urlencode(
                    {
                        "next": request.get_full_path(),
                        "motivo": motivo,
                    }
                )
                return redirect(
                    f"{settings.LOGIN_URL}?{query}"
                )

        return self.get_response(request)
