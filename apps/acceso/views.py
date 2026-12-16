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
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import SolicitarAccesoForm
from .limites import (
    confirmar_envio,
    motivo_ventana,
    registrar_bloqueo_turnstile,
    registrar_solicitud,
)
from .models import MagicLinkRequest, MagicLinkToken
from .turnstile import verificar_turnstile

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
    return motivo_ventana(email, ip) == ""


def _hostname_de_peticion(request):
    host = request.get_host().strip().lower()

    if host.startswith("["):
        return host[1:].split("]", 1)[0]

    return host.split(":", 1)[0]


def _mensaje_turnstile(resultado):
    if resultado.reason == "expired":
        return (
            "El desafío de seguridad venció o ya fue utilizado. "
            "Intenta de nuevo."
        )

    if resultado.retryable:
        return (
            "El servicio de verificación no está disponible temporalmente. "
            "Intenta de nuevo en unos minutos."
        )

    return (
        "No pudimos validar el desafío de seguridad. "
        "Intenta de nuevo."
    )


def _contexto_solicitud(request, formulario, next_url, **extra):
    contexto = {
        "form": formulario,
        "aviso": _aviso_de_acceso(request),
        "next": next_url or "",
        "turnstile_site_key": settings.CLOUDFLARE_SITE_KEY,
    }
    contexto.update(extra)
    return contexto


def _enviar_enlace(
    request,
    usuario,
    email,
    ip,
    reserva,
    next_url=None,
):
    registro = None

    try:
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
            confirmacion = (
                f"{confirmacion}?{urlencode({'next': next_url})}"
            )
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

        mensaje.send(fail_silently=False)
    except Exception as exc:
        if registro is not None:
            registro.delete()

        logger.error(
            "No fue posible enviar el enlace de acceso (%s, status=%s).",
            type(exc).__name__,
            getattr(exc, "status_code", None),
        )

        try:
            confirmar_envio(reserva, aceptado=False)
        except Exception as error:
            logger.error(
                "No fue posible liberar la cuota de acceso (%s).",
                type(error).__name__,
            )
        return False

    try:
        confirmar_envio(reserva, aceptado=True)
    except Exception as exc:
        logger.error(
            "No fue posible registrar el envío aceptado (%s).",
            type(exc).__name__,
        )

    return True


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
                _contexto_solicitud(request, formulario, next_url),
                status=400,
            )

        email = formulario.cleaned_data["email"].strip().lower()
        ip = _client_ip(request)
        token = (request.POST.get("cf-turnstile-response") or "").strip()
        resultado = verificar_turnstile(
            token,
            remote_ip=ip,
            expected_hostname=_hostname_de_peticion(request),
        )

        if not resultado.ok:
            try:
                registrar_bloqueo_turnstile(
                    email=email,
                    ip=ip,
                    motivo=resultado.reason,
                )
            except Exception as exc:
                logger.error(
                    "No fue posible registrar el bloqueo de Turnstile (%s).",
                    type(exc).__name__,
                )

            logger.warning(
                "Solicitud de acceso bloqueada por Turnstile (%s).",
                resultado.reason,
            )
            return render(
                request,
                "acceso/solicitar.html",
                _contexto_solicitud(
                    request,
                    formulario,
                    next_url,
                    turnstile_error=_mensaje_turnstile(resultado),
                ),
                status=503 if resultado.retryable else 400,
            )

        token_hash = (
            hashlib.sha256(token.encode("utf-8")).hexdigest()
            if token
            else None
        )

        if (
            token_hash
            and MagicLinkRequest.objects.filter(
                turnstile_token_hash=token_hash,
            ).exists()
        ):
            try:
                registrar_bloqueo_turnstile(
                    email=email,
                    ip=ip,
                    motivo="duplicate",
                )
            except Exception as exc:
                logger.error(
                    "No fue posible registrar el bloqueo de Turnstile (%s).",
                    type(exc).__name__,
                )

            logger.warning(
                "Solicitud de acceso bloqueada por Turnstile (duplicate)."
            )
            return render(
                request,
                "acceso/solicitar.html",
                _contexto_solicitud(
                    request,
                    formulario,
                    next_url,
                    turnstile_error=(
                        "El desafío de seguridad venció o ya fue utilizado. "
                        "Intenta de nuevo."
                    ),
                ),
                status=400,
            )

        usuario = _usuario_autorizado(email)

        try:
            reserva = registrar_solicitud(
                email=email,
                ip=ip,
                usuario=usuario,
                token_hash=token_hash,
            )
        except IntegrityError:
            logger.warning(
                "Solicitud de acceso bloqueada por Turnstile (duplicate)."
            )
            return render(
                request,
                "acceso/solicitar.html",
                _contexto_solicitud(
                    request,
                    formulario,
                    next_url,
                    turnstile_error=(
                        "El desafío de seguridad venció o ya fue utilizado. "
                        "Intenta de nuevo."
                    ),
                ),
                status=400,
            )

        if not reserva.permitida:
            logger.warning(
                "Solicitud de acceso bloqueada (%s).",
                reserva.motivo,
            )
            return render(request, "acceso/enviado.html")

        _enviar_enlace(
            request,
            usuario,
            email,
            ip,
            reserva,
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
        _contexto_solicitud(request, formulario, next_url),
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
