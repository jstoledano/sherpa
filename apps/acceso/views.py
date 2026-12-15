import hashlib
import ipaddress
import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.core.mail import EmailMessage
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import SolicitarAccesoForm
from .models import MagicLinkRequest, MagicLinkToken

logger = logging.getLogger("acceso")


def _redes_proxy_confiables():
    valor = getattr(settings, "TRUSTED_PROXY_IPS", [])
    if not valor:
        return []
    entradas = valor.split(",") if isinstance(valor, str) else valor
    redes = []

    for entrada in entradas:
        entrada = str(entrada).strip()
        if not entrada:
            continue
        try:
            redes.append(ipaddress.ip_network(entrada, strict=False))
        except ValueError:
            logger.warning(
                "Entrada inválida en TRUSTED_PROXY_IPS: %r",
                entrada,
            )

    return redes


def _normalizar_ip(valor):
    try:
        ip = ipaddress.ip_address(str(valor).strip())
    except ValueError:
        return None

    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return ip.ipv4_mapped

    return ip


def _es_proxy_confiable(ip, redes):
    return any(
        ip.version == red.version and ip in red
        for red in redes
    )


def _client_ip(request):
    remote = _normalizar_ip(request.META.get("REMOTE_ADDR", ""))

    if remote is None:
        return None

    redes = _redes_proxy_confiables()

    if not _es_proxy_confiable(remote, redes):
        return str(remote)

    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if not forwarded:
        return str(remote)

    cadena = []

    for parte in forwarded.split(","):
        ip = _normalizar_ip(parte)
        if ip is None:
            return str(remote)
        cadena.append(ip)

    for ip in reversed(cadena):
        if _es_proxy_confiable(ip, redes):
            continue
        return str(ip)

    return str(remote)


def _usuario_autorizado(email):
    usuarios = User.objects.filter(
        email__iexact=email,
        is_active=True,
    )

    if usuarios.count() != 1:
        return None

    usuario = usuarios.first()
    permiso = settings.MAGIC_LINK_REQUIRED_PERMISSION

    if permiso and not usuario.has_perm(permiso):
        return None

    return usuario


def _usuario_sigue_autorizado(usuario, email):
    if not usuario.is_active:
        return False

    if usuario.email.lower() != email.lower():
        return False

    permiso = settings.MAGIC_LINK_REQUIRED_PERMISSION

    if permiso and not usuario.has_perm(permiso):
        return False

    return True


def _aviso_de_acceso(request):
    motivo = request.GET.get("motivo")

    if motivo == "sesion":
        return "Tu sesión terminó. Solicita un nuevo enlace para continuar"

    if motivo == "acceso":
        return "Solicita un enlace para continuar"

    return None


def _next_seguro(request, destino):
    destino = (destino or "").strip()

    if (
        not destino
        or not destino.startswith("/")
        or destino.startswith("//")
        or "\\" in destino
        or "\r" in destino
        or "\n" in destino
    ):
        return None

    if not url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return None

    return destino


def _next_de_peticion(request):
    candidato = (
        request.POST.get("next")
        or request.GET.get("next")
        or request.session.get("acceso_next")
    )
    return _next_seguro(request, candidato)


def _rate_limit_ok(email, ip):
    ventana = timezone.now() - timedelta(
        minutes=settings.MAGIC_LINK_WINDOW_MINUTES
    )

    solicitudes_email = MagicLinkRequest.objects.filter(
        email__iexact=email,
        created_at__gte=ventana,
    ).count()

    if solicitudes_email >= settings.MAGIC_LINK_MAX_PER_EMAIL:
        return False

    if ip:
        solicitudes_ip = MagicLinkRequest.objects.filter(
            ip=ip,
            created_at__gte=ventana,
        ).count()

        if solicitudes_ip >= settings.MAGIC_LINK_MAX_PER_IP:
            return False

    return True


def _enviar_enlace(
    request,
    usuario,
    email,
    ip,
    solicitud,
    next_url=None,
):
    token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expira = timezone.now() + timedelta(
        minutes=settings.MAGIC_LINK_TTL_MINUTES
    )

    MagicLinkToken.objects.filter(
        user=usuario,
        used_at__isnull=True,
    ).delete()

    registro = MagicLinkToken.objects.create(
        user=usuario,
        email=email,
        token_hash=token_hash,
        expires_at=expira,
        requested_ip=ip,
    )

    confirmacion = request.build_absolute_uri(
        reverse("magic_link_confirm")
    )
    if next_url:
        confirmacion = f"{confirmacion}?{urlencode({'next': next_url})}"
    enlace = confirmacion + "#" + token

    mensaje = EmailMessage(
        "Acceso al Cuadro de Mando Integral",
        (
            "Hola:\n\n"
            "Recibimos una solicitud para entrar al Cuadro de Mando "
            "Integral.\n\n"
            f"Abre este enlace para entrar:\n{enlace}\n\n"
            f"El enlace vence en {settings.MAGIC_LINK_TTL_MINUTES} "
            "minutos y solo puede usarse una vez.\n\n"
            "Si no solicitaste este acceso, ignora este mensaje.\n"
        ),
        settings.DEFAULT_FROM_EMAIL,
        [email],
    )
    mensaje.esp_extra = {
        "o:tracking-clicks": False,
        "o:tracking-opens": False,
    }

    try:
        mensaje.send(fail_silently=False)
    except Exception as exc:
        registro.delete()
        logger.error(
            "No fue posible enviar el enlace de acceso (%s).",
            type(exc).__name__,
        )
        return

    solicitud.sent = True
    solicitud.save(update_fields=["sent"])


@never_cache
def solicitar_acceso(request):
    next_url = _next_de_peticion(request)

    if request.user.is_authenticated:
        return redirect(next_url or settings.LOGIN_REDIRECT_URL)

    if request.method == "POST":
        formulario = SolicitarAccesoForm(request.POST)

        if next_url:
            request.session["acceso_next"] = next_url
        else:
            request.session.pop("acceso_next", None)

        if not formulario.is_valid():
            return render(
                request,
                "acceso/solicitar.html",
                {
                    "form": formulario,
                    "aviso": _aviso_de_acceso(request),
                    "next": next_url or "",
                },
                status=400,
            )

        email = formulario.cleaned_data["email"].strip().lower()
        ip = _client_ip(request)
        usuario = _usuario_autorizado(email)
        permitido = _rate_limit_ok(email, ip)

        solicitud = MagicLinkRequest.objects.create(
            email=email,
            ip=ip,
            user=usuario,
        )

        if permitido and usuario is not None:
            _enviar_enlace(
                request,
                usuario,
                email,
                ip,
                solicitud,
                next_url=next_url,
            )

        return render(request, "acceso/enviado.html")

    if next_url:
        request.session["acceso_next"] = next_url
    else:
        request.session.pop("acceso_next", None)

    formulario = SolicitarAccesoForm()
    return render(
        request,
        "acceso/solicitar.html",
        {
            "form": formulario,
            "aviso": _aviso_de_acceso(request),
            "next": next_url or "",
        },
    )


@never_cache
def enlace_enviado(request):
    return render(request, "acceso/enviado.html")


@never_cache
def confirmar_enlace(request):
    next_url = _next_de_peticion(request)

    if next_url:
        request.session["acceso_next"] = next_url

    if request.user.is_authenticated:
        return redirect(next_url or settings.LOGIN_REDIRECT_URL)

    return render(
        request,
        "acceso/confirmar.html",
        {"next": next_url or ""},
    )


@require_POST
@never_cache
def canjear_enlace(request):
    token = (request.POST.get("token") or "").strip()

    if not token:
        return render(
            request,
            "acceso/invalido.html",
            status=400,
        )

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    next_url = _next_de_peticion(request)
    request.session.pop("acceso_next", None)

    with transaction.atomic():
        registro = (
            MagicLinkToken.objects.select_for_update()
            .filter(token_hash=token_hash)
            .first()
        )
        ahora = timezone.now()

        if (
            registro is None
            or registro.used_at is not None
            or registro.expires_at <= ahora
            or not _usuario_sigue_autorizado(
                registro.user,
                registro.email,
            )
        ):
            return render(
                request,
                "acceso/invalido.html",
                status=400,
            )

        registro.used_at = ahora
        registro.save(update_fields=["used_at"])

        login(
            request,
            registro.user,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        request.session.set_expiry(
            ahora + timedelta(seconds=settings.SESSION_COOKIE_AGE)
        )

    return redirect(next_url or settings.LOGIN_REDIRECT_URL)
