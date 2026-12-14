from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect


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
                query = urlencode(
                    {"next": request.get_full_path()}
                )
                return redirect(
                    f"{settings.LOGIN_URL}?{query}"
                )

        return self.get_response(request)
