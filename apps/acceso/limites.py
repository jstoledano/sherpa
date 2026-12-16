from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import MagicLinkQuota, MagicLinkRequest


@dataclass(frozen=True)
class Reserva:
    permitida: bool
    motivo: str
    solicitud: MagicLinkRequest
    cuota_global_id: int | None = None
    cuota_email_id: int | None = None


def _cuota_bloqueada(day, email):
    MagicLinkQuota.objects.get_or_create(day=day, email=email)
    return MagicLinkQuota.objects.select_for_update().get(
        day=day,
        email=email,
    )


def motivo_ventana(email, ip):
    ventana = timezone.now() - timedelta(
        minutes=settings.MAGIC_LINK_WINDOW_MINUTES
    )
    solicitudes = MagicLinkRequest.objects.filter(
        created_at__gte=ventana,
    ).exclude(
        blocked_reason__startswith="turnstile_",
    )

    if solicitudes.filter(email__iexact=email).count() >= (
        settings.MAGIC_LINK_MAX_PER_EMAIL
    ):
        return MagicLinkRequest.REASON_RATE_LIMIT_EMAIL

    if ip and solicitudes.filter(ip=ip).count() >= (
        settings.MAGIC_LINK_MAX_PER_IP
    ):
        return MagicLinkRequest.REASON_RATE_LIMIT_IP

    return ""


def registrar_solicitud(*, email, ip, usuario, token_hash=None):
    ahora = timezone.now()
    hoy = timezone.localdate(ahora)

    with transaction.atomic():
        cuota_global = _cuota_bloqueada(hoy, "")
        cuota_email = _cuota_bloqueada(hoy, email)
        motivo = motivo_ventana(email, ip)

        if not motivo and usuario is None:
            motivo = MagicLinkRequest.REASON_NOT_AUTHORIZED

        if (
            not motivo
            and cuota_global.reserved
            >= settings.MAGIC_LINK_DAILY_GLOBAL_LIMIT
        ):
            motivo = MagicLinkRequest.REASON_DAILY_GLOBAL

        if (
            not motivo
            and cuota_email.reserved
            >= settings.MAGIC_LINK_DAILY_PER_EMAIL_LIMIT
        ):
            motivo = MagicLinkRequest.REASON_DAILY_EMAIL

        if not motivo and cuota_email.last_attempt_at is not None:
            enfriamiento = timedelta(
                seconds=settings.MAGIC_LINK_EMAIL_COOLDOWN_SECONDS
            )
            if ahora - cuota_email.last_attempt_at < enfriamiento:
                motivo = MagicLinkRequest.REASON_COOLDOWN

        if motivo:
            solicitud = MagicLinkRequest.objects.create(
                email=email,
                ip=ip,
                user=usuario,
                status=MagicLinkRequest.STATUS_BLOCKED,
                blocked_reason=motivo,
                turnstile_token_hash=token_hash,
            )
            return Reserva(False, motivo, solicitud)

        cuota_global.reserved += 1
        cuota_global.save(update_fields=["reserved"])

        cuota_email.reserved += 1
        cuota_email.last_attempt_at = ahora
        cuota_email.save(
            update_fields=["reserved", "last_attempt_at"]
        )

        solicitud = MagicLinkRequest.objects.create(
            email=email,
            ip=ip,
            user=usuario,
            status=MagicLinkRequest.STATUS_ATTEMPTED,
            turnstile_token_hash=token_hash,
        )
        return Reserva(
            True,
            "",
            solicitud,
            cuota_global.pk,
            cuota_email.pk,
        )


def registrar_bloqueo_turnstile(*, email, ip, motivo):
    permitidos = {
        "invalid",
        "expired",
        "duplicate",
        "unavailable",
    }
    sufijo = motivo if motivo in permitidos else "invalid"

    return MagicLinkRequest.objects.create(
        email=email,
        ip=ip,
        user=None,
        status=MagicLinkRequest.STATUS_BLOCKED,
        blocked_reason=f"turnstile_{sufijo}",
    )


def _liberar_reserva(pk):
    if not pk:
        return

    with transaction.atomic():
        cuota = (
            MagicLinkQuota.objects.select_for_update()
            .filter(pk=pk)
            .first()
        )

        if cuota is None or cuota.reserved <= 0:
            return

        cuota.reserved -= 1
        cuota.save(update_fields=["reserved"])


def confirmar_envio(reserva, aceptado):
    solicitud = reserva.solicitud

    if aceptado:
        solicitud.status = MagicLinkRequest.STATUS_ACCEPTED
        solicitud.sent = True
        solicitud.save(update_fields=["status", "sent"])

        ids = [
            pk
            for pk in (reserva.cuota_global_id, reserva.cuota_email_id)
            if pk
        ]
        if ids:
            MagicLinkQuota.objects.filter(pk__in=ids).update(
                accepted=F("accepted") + 1
            )
        return

    solicitud.status = MagicLinkRequest.STATUS_FAILED
    solicitud.sent = False
    solicitud.save(update_fields=["status", "sent"])
    _liberar_reserva(reserva.cuota_global_id)
    _liberar_reserva(reserva.cuota_email_id)
