import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger("acceso")

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
MAX_RESPONSE_BYTES = 65536
MAX_FUTURE_SKEW_SECONDS = 60


@dataclass(frozen=True)
class TurnstileResult:
    ok: bool
    reason: str = ""
    retryable: bool = False


def _hostname(valor):
    if not valor:
        return ""

    valor = str(valor).strip().lower().rstrip(".")

    if valor.startswith("["):
        return valor[1:].split("]", 1)[0]

    return valor.split(":", 1)[0]


def _timestamp(valor):
    if not valor:
        return None

    try:
        fecha = datetime.fromisoformat(
            str(valor).replace("Z", "+00:00")
        )
    except (TypeError, ValueError):
        return None

    if timezone.is_naive(fecha):
        fecha = timezone.make_aware(fecha, dt_timezone.utc)

    return fecha


def verificar_turnstile(
    token,
    remote_ip=None,
    expected_hostname=None,
):
    token = (token or "").strip()

    if not token:
        return TurnstileResult(False, "invalid")

    secreto = getattr(settings, "CLOUDFLARE_SECRET_KEY", "")

    if not secreto:
        logger.error(
            "CLOUDFLARE_SECRET_KEY no configurada; Turnstile fail closed."
        )
        return TurnstileResult(False, "unavailable", retryable=True)

    datos = {
        "secret": secreto,
        "response": token,
    }

    if remote_ip:
        datos["remoteip"] = remote_ip

    solicitud = Request(
        SITEVERIFY_URL,
        data=urlencode(datos).encode("utf-8"),
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Sherpa/1.0",
        },
        method="POST",
    )
    timeout = getattr(settings, "TURNSTILE_TIMEOUT_SECONDS", 5)

    try:
        respuesta = urlopen(solicitud, timeout=timeout)
        cuerpo = respuesta.read(MAX_RESPONSE_BYTES)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        logger.warning(
            "Turnstile no disponible (%s).",
            type(exc).__name__,
        )
        return TurnstileResult(False, "unavailable", retryable=True)
    except Exception as exc:
        logger.warning(
            "Turnstile no disponible (%s).",
            type(exc).__name__,
        )
        return TurnstileResult(False, "unavailable", retryable=True)

    try:
        payload = json.loads(cuerpo.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        logger.warning("Turnstile devolvió una respuesta ilegible.")
        return TurnstileResult(False, "unavailable", retryable=True)

    if not isinstance(payload, dict):
        logger.warning("Turnstile devolvió una respuesta inválida.")
        return TurnstileResult(False, "unavailable", retryable=True)

    codigos = payload.get("error-codes") or []

    if not isinstance(codigos, list):
        codigos = []

    if not payload.get("success"):
        if "internal-error" in codigos:
            logger.warning("Turnstile reportó internal-error.")
            return TurnstileResult(False, "unavailable", retryable=True)

        if "timeout-or-duplicate" in codigos:
            return TurnstileResult(False, "expired")

        return TurnstileResult(False, "invalid")

    hostname = _hostname(payload.get("hostname"))
    esperado = _hostname(expected_hostname)

    if not hostname or (esperado and hostname != esperado):
        logger.warning("Turnstile rechazado por hostname.")
        return TurnstileResult(False, "invalid")

    fecha = _timestamp(payload.get("challenge_ts"))

    if fecha is None:
        return TurnstileResult(False, "expired")

    ahora = timezone.now()
    edad = (ahora - fecha).total_seconds()
    max_age = getattr(settings, "TURNSTILE_MAX_AGE_SECONDS", 300)

    if edad > max_age:
        return TurnstileResult(False, "expired")

    if edad < -MAX_FUTURE_SKEW_SECONDS:
        return TurnstileResult(False, "invalid")

    return TurnstileResult(True)
