import hashlib
import json
import re
import tempfile
import threading
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from django.conf import settings
from django.contrib.auth.models import Permission, User
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections
from django.test import (
    Client,
    RequestFactory,
    SimpleTestCase,
    TestCase,
    TransactionTestCase,
    override_settings,
)
from django.urls import reverse
from django.utils import timezone

from apps.cartografia import views as cartografia_views
from apps.cartografia.models import (
    Distrito,
    DistritoLocal,
    Entidad,
    Municipio,
    Pusinex,
    Seccion,
)

from .models import MagicLinkQuota, MagicLinkRequest, MagicLinkToken
from .turnstile import TurnstileResult, verificar_turnstile
from .views import _client_ip

MAGIC_SETTINGS = {
    "EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend",
    "MAGIC_LINK_REQUIRED_PERMISSION": "cartografia.view_seccion",
    "MAGIC_LINK_MAX_PER_EMAIL": 5,
    "MAGIC_LINK_MAX_PER_IP": 20,
    "MAGIC_LINK_WINDOW_MINUTES": 15,
    "MAGIC_LINK_TTL_MINUTES": 15,
    "MAGIC_LINK_DAILY_GLOBAL_LIMIT": 30,
    "MAGIC_LINK_DAILY_PER_EMAIL_LIMIT": 4,
    "MAGIC_LINK_EMAIL_COOLDOWN_SECONDS": 0,
    "CLOUDFLARE_SITE_KEY": "test-site-key",
    "CLOUDFLARE_SECRET_KEY": "test-secret",
    "TURNSTILE_TIMEOUT_SECONDS": 5,
    "TURNSTILE_MAX_AGE_SECONDS": 300,
    "SESSION_COOKIE_AGE": 28800,
    "SESSION_COOKIE_SECURE": False,
    "CSRF_COOKIE_SECURE": False,
}


class _RespuestaSiteverify:
    def __init__(self, payload):
        self.payload = payload

    def read(self, limite=-1):
        return json.dumps(self.payload).encode("utf-8")


@override_settings(
    CLOUDFLARE_SECRET_KEY="test-secret",
    TURNSTILE_TIMEOUT_SECONDS=5,
    TURNSTILE_MAX_AGE_SECONDS=300,
)
class TurnstileSiteverifyTests(SimpleTestCase):
    def _respuesta(self, **cambios):
        payload = {
            "success": True,
            "hostname": "testserver",
            "challenge_ts": timezone.now().isoformat().replace(
                "+00:00",
                "Z",
            ),
        }
        payload.update(cambios)
        return _RespuestaSiteverify(payload)

    def test_siteverify_valido(self):
        with patch(
            "apps.acceso.turnstile.urlopen",
            return_value=self._respuesta(),
        ):
            resultado = verificar_turnstile(
                "token",
                expected_hostname="testserver",
            )

        self.assertTrue(resultado.ok)

    def test_siteverify_invalido(self):
        with patch(
            "apps.acceso.turnstile.urlopen",
            return_value=self._respuesta(
                success=False,
                **{"error-codes": ["invalid-input-response"]},
            ),
        ):
            resultado = verificar_turnstile(
                "token",
                expected_hostname="testserver",
            )

        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.reason, "invalid")

    def test_siteverify_expirado(self):
        vencido = (
            timezone.now() - timedelta(seconds=301)
        ).isoformat().replace("+00:00", "Z")

        with patch(
            "apps.acceso.turnstile.urlopen",
            return_value=self._respuesta(challenge_ts=vencido),
        ):
            resultado = verificar_turnstile(
                "token",
                expected_hostname="testserver",
            )

        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.reason, "expired")

    def test_siteverify_hostname_incorrecto(self):
        with patch(
            "apps.acceso.turnstile.urlopen",
            return_value=self._respuesta(hostname="otro.example"),
        ):
            resultado = verificar_turnstile(
                "token",
                expected_hostname="testserver",
            )

        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.reason, "invalid")

    def test_siteverify_duplicado(self):
        with patch(
            "apps.acceso.turnstile.urlopen",
            return_value=self._respuesta(
                success=False,
                **{"error-codes": ["timeout-or-duplicate"]},
            ),
        ):
            resultado = verificar_turnstile(
                "token",
                expected_hostname="testserver",
            )

        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.reason, "expired")

    def test_siteverify_no_disponible(self):
        with patch(
            "apps.acceso.turnstile.urlopen",
            side_effect=URLError("sin conexión"),
        ):
            resultado = verificar_turnstile(
                "token",
                expected_hostname="testserver",
            )

        self.assertFalse(resultado.ok)
        self.assertEqual(resultado.reason, "unavailable")
        self.assertTrue(resultado.retryable)


@override_settings(**MAGIC_SETTINGS)
class MagicLinkTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.permiso = Permission.objects.get(codename="view_seccion")
        cls.usuario = User.objects.create_user(
            "autorizado",
            email="autorizado@example.com",
            password="x",
        )
        cls.usuario.user_permissions.add(cls.permiso)

        cls.inactivo = User.objects.create_user(
            "inactivo",
            email="inactivo@example.com",
            password="x",
            is_active=False,
        )
        cls.inactivo.user_permissions.add(cls.permiso)

        cls.sin_permiso = User.objects.create_user(
            "sinpermiso",
            email="sinpermiso@example.com",
            password="x",
        )

    def setUp(self):
        mail.outbox = []
        self._turnstile = patch(
            "apps.acceso.views.verificar_turnstile",
            return_value=TurnstileResult(ok=True, reason="ok"),
        )
        self._turnstile.start()
        self.addCleanup(self._turnstile.stop)

    def solicitar(self, email, token=""):
        datos = {"email": email}
        if token:
            datos["cf-turnstile-response"] = token
        return self.client.post(reverse("login"), datos)

    def extraer_token(self):
        self.assertTrue(mail.outbox)
        cuerpo = mail.outbox[-1].body
        coincidencia = re.search(
            r"/login/enlace/(?:\?[^#]*)?#([A-Za-z0-9_\-]+)",
            cuerpo,
        )
        self.assertIsNotNone(coincidencia)
        return coincidencia.group(1)

    def test_solicitud_autorizada_crea_token_hasheado_y_envia(self):
        respuesta = self.solicitar(self.usuario.email)

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Si el correo está registrado y autorizado",
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/login/enlace/#", mail.outbox[0].body)

        token = self.extraer_token()
        registro = MagicLinkToken.objects.get()
        self.assertNotEqual(registro.token_hash, token)
        self.assertEqual(
            registro.token_hash,
            hashlib.sha256(token.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(registro.user, self.usuario)
        self.assertIsNone(registro.used_at)
        self.assertGreater(registro.expires_at, timezone.now())

        solicitud = MagicLinkRequest.objects.get()
        self.assertTrue(solicitud.sent)
        self.assertEqual(solicitud.user, self.usuario)

    def test_correo_desconocido_misma_respuesta(self):
        respuesta = self.solicitar("nadie@example.com")

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Si el correo está registrado y autorizado",
        )
        self.assertEqual(mail.outbox, [])
        self.assertFalse(MagicLinkToken.objects.exists())
        solicitud = MagicLinkRequest.objects.get()
        self.assertIsNone(solicitud.user)
        self.assertFalse(solicitud.sent)

    def test_usuario_inactivo_no_recibe_enlace(self):
        respuesta = self.solicitar(self.inactivo.email)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(MagicLinkToken.objects.exists())
        self.assertFalse(MagicLinkRequest.objects.get().sent)

    def test_usuario_sin_permiso_no_recibe_enlace(self):
        respuesta = self.solicitar(self.sin_permiso.email)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(MagicLinkToken.objects.exists())

    def test_respuesta_identica_para_autorizado_y_desconocido(self):
        autorizado = self.solicitar(self.usuario.email)
        desconocido = self.solicitar("otro@example.com")

        self.assertEqual(autorizado.status_code, 200)
        self.assertEqual(desconocido.status_code, 200)
        self.assertEqual(autorizado.content, desconocido.content)

    def test_get_confirmacion_no_consume(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()

        respuesta = self.client.get(reverse("magic_link_confirm"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Confirma para verificar el enlace.")
        self.assertNotContains(respuesta, "Todavía no se ha consumido")
        self.assertNotContains(respuesta, "Enlace listo")
        self.assertNotIn(token, respuesta.content.decode())
        self.assertIsNone(MagicLinkToken.objects.get().used_at)
        self.assertNotIn("_auth_user_id", self.client.session)

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )
        self.assertEqual(respuesta.status_code, 302)

    def test_canje_autorizado_inicia_sesion_y_marca_usado(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.url, reverse("cartografia:index"))
        self.assertEqual(
            self.client.session["_auth_user_id"],
            str(self.usuario.pk),
        )
        self.assertIsNotNone(MagicLinkToken.objects.get().used_at)

    def test_reuso_rechazado(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        self.client.post(reverse("magic_link_redeem"), {"token": token})

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )
        self.assertEqual(respuesta.status_code, 400)

    def test_enlace_vencido_rechazado_sin_consumir(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        registro = MagicLinkToken.objects.get()
        registro.expires_at = timezone.now() - timedelta(minutes=1)
        registro.save(update_fields=["expires_at"])

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )
        self.assertEqual(respuesta.status_code, 400)
        self.assertIsNone(MagicLinkToken.objects.get().used_at)

    def test_enlace_vence_quince_minutos_despues_de_emitirse(self):
        momento = timezone.now()
        with patch(
            "apps.acceso.views.timezone.now",
            return_value=momento,
        ):
            self.solicitar(self.usuario.email)

        registro = MagicLinkToken.objects.get()
        self.assertEqual(
            registro.expires_at,
            momento + timedelta(minutes=15),
        )
        self.assertIn("vence en 15 minutos", mail.outbox[-1].body)

    def test_enlace_vencido_en_el_limite_exacto_rechazado_sin_consumir(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        registro = MagicLinkToken.objects.get()

        with patch(
            "apps.acceso.views.timezone.now",
            return_value=registro.expires_at,
        ):
            respuesta = self.client.post(
                reverse("magic_link_redeem"),
                {"token": token},
            )

        self.assertEqual(respuesta.status_code, 400)
        registro.refresh_from_db()
        self.assertIsNone(registro.used_at)

    def test_canje_fija_vencimiento_absoluto_de_ocho_horas(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        momento = timezone.now()

        with patch(
            "apps.acceso.views.timezone.now",
            return_value=momento,
        ):
            respuesta = self.client.post(
                reverse("magic_link_redeem"),
                {"token": token},
            )

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(settings.SESSION_COOKIE_AGE, 28800)
        vencimiento = momento + timedelta(seconds=28800)
        self.assertEqual(
            self.client.session.get_expiry_date(),
            vencimiento,
        )
        sesion_db = Session.objects.get(
            session_key=self.client.session.session_key
        )
        self.assertEqual(sesion_db.expire_date, vencimiento)
        sesion = self.client.session
        sesion["actividad"] = "prueba"
        sesion.save()
        sesion_db.refresh_from_db()
        self.assertEqual(sesion_db.expire_date, vencimiento)
        self.assertEqual(
            self.client.session.get_expiry_date(),
            vencimiento,
        )

    def test_canje_con_next_interno_redirige_a_ruta_solicitada(self):
        destino = "/cartografia/seccion/466"
        self.client.get(reverse("login"), {"next": destino})
        self.client.post(
            reverse("login"),
            {"email": self.usuario.email},
        )
        token = self.extraer_token()
        self.assertIn(
            "next=%2Fcartografia%2Fseccion%2F466",
            mail.outbox[-1].body,
        )

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.url, destino)

    def test_canje_rechaza_next_externo_y_vuelve_al_destino_por_defecto(self):
        for destino in (
            "https://ejemplo-externo.invalid/",
            "//ejemplo-externo.invalid/",
        ):
            with self.subTest(destino=destino):
                self.client.logout()
                self.solicitar(self.usuario.email)
                token = self.extraer_token()
                respuesta = self.client.post(
                    reverse("magic_link_redeem"),
                    {"token": token, "next": destino},
                )
                self.assertEqual(respuesta.status_code, 302)
                self.assertEqual(
                    respuesta.url,
                    reverse("cartografia:index"),
                )

    def test_post_login_sin_csrf_rechazado(self):
        cliente = Client(enforce_csrf_checks=True)
        respuesta = cliente.post(
            reverse("login"),
            {"email": self.usuario.email},
        )
        self.assertEqual(respuesta.status_code, 403)

    def test_reuso_con_sesion_activa_conserva_sesion_y_vencimiento(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )
        usuario_id = self.client.session["_auth_user_id"]
        vencimiento = self.client.session.get_expiry_date()

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(
            self.client.session["_auth_user_id"],
            usuario_id,
        )
        self.assertEqual(
            self.client.session.get_expiry_date(),
            vencimiento,
        )
        confirmacion = self.client.get(reverse("magic_link_confirm"))
        self.assertEqual(confirmacion.status_code, 302)

    def test_cuenta_desactivada_al_canjear_rechazada(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        User.objects.filter(pk=self.usuario.pk).update(
            is_active=False
        )

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )
        self.assertEqual(respuesta.status_code, 400)
        self.assertIsNone(MagicLinkToken.objects.get().used_at)

    def test_correo_cambiado_al_canjear_rechazado(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        User.objects.filter(pk=self.usuario.pk).update(
            email="cambiado@example.com"
        )

        respuesta = self.client.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )
        self.assertEqual(respuesta.status_code, 400)

    def test_sin_token_rechazado(self):
        respuesta = self.client.post(reverse("magic_link_redeem"), {})
        self.assertEqual(respuesta.status_code, 400)

    def test_post_sin_csrf_rechazado(self):
        self.solicitar(self.usuario.email)
        token = self.extraer_token()
        cliente = Client(enforce_csrf_checks=True)

        respuesta = cliente.post(
            reverse("magic_link_redeem"),
            {"token": token},
        )
        self.assertEqual(respuesta.status_code, 403)

        cliente.get(reverse("magic_link_confirm"))
        csrf = cliente.cookies["csrftoken"].value
        respuesta = cliente.post(
            reverse("magic_link_redeem"),
            {"token": token, "csrfmiddlewaretoken": csrf},
        )
        self.assertEqual(respuesta.status_code, 302)

    def test_rate_limit_por_correo(self):
        with self.settings(MAGIC_LINK_MAX_PER_EMAIL=2):
            for _ in range(3):
                respuesta = self.solicitar(self.usuario.email)
                self.assertEqual(respuesta.status_code, 200)

        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(
            MagicLinkRequest.objects.filter(
                email=self.usuario.email
            ).count(),
            3,
        )

    def test_rate_limit_por_ip(self):
        with self.settings(
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=1,
        ):
            self.solicitar(self.usuario.email)
            self.solicitar(self.usuario.email)

        self.assertEqual(len(mail.outbox), 1)

    def test_rate_limit_usa_ip_confiable_de_cadena(self):
        with self.settings(
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=1,
            TRUSTED_PROXY_IPS=["10.0.0.0/8"],
        ):
            self.client.post(
                reverse("login"),
                {"email": self.usuario.email},
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="203.0.113.1",
            )
            self.client.post(
                reverse("login"),
                {"email": self.usuario.email},
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="203.0.113.2",
            )
            self.client.post(
                reverse("login"),
                {"email": self.usuario.email},
                REMOTE_ADDR="10.0.0.5",
                HTTP_X_FORWARDED_FOR="203.0.113.1",
            )

        self.assertEqual(len(mail.outbox), 2)

    def test_rate_limit_ignora_xff_de_cliente_no_confiable(self):
        with self.settings(
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=1,
            TRUSTED_PROXY_IPS=["10.0.0.0/8"],
        ):
            self.client.post(
                reverse("login"),
                {"email": self.usuario.email},
                REMOTE_ADDR="198.51.100.10",
                HTTP_X_FORWARDED_FOR="203.0.113.1",
            )
            self.client.post(
                reverse("login"),
                {"email": self.usuario.email},
                REMOTE_ADDR="198.51.100.10",
                HTTP_X_FORWARDED_FOR="203.0.113.2",
            )

        self.assertEqual(len(mail.outbox), 1)

    def test_turnstile_valido_envia(self):
        respuesta = self.solicitar(
            self.usuario.email,
            token="token-valido",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        solicitud = MagicLinkRequest.objects.get()
        self.assertEqual(
            solicitud.status,
            MagicLinkRequest.STATUS_ACCEPTED,
        )
        self.assertTrue(solicitud.sent)

    def test_turnstile_invalido_no_envia_y_conserva_correo(self):
        with patch(
            "apps.acceso.views.verificar_turnstile",
            return_value=TurnstileResult(False, "invalid"),
        ):
            respuesta = self.solicitar(
                self.usuario.email,
                token="token-invalido",
            )

        self.assertEqual(respuesta.status_code, 400)
        self.assertContains(
            respuesta,
            "No pudimos validar el desafío de seguridad",
            status_code=400,
        )
        self.assertContains(
            respuesta,
            'value="autorizado@example.com"',
            status_code=400,
        )
        self.assertEqual(mail.outbox, [])
        self.assertFalse(MagicLinkToken.objects.exists())
        solicitud = MagicLinkRequest.objects.get()
        self.assertEqual(
            solicitud.status,
            MagicLinkRequest.STATUS_BLOCKED,
        )
        self.assertEqual(
            solicitud.blocked_reason,
            MagicLinkRequest.REASON_TURNSTILE_INVALID,
        )

    def test_turnstile_expirado_no_envia(self):
        with patch(
            "apps.acceso.views.verificar_turnstile",
            return_value=TurnstileResult(False, "expired"),
        ):
            respuesta = self.solicitar(
                self.usuario.email,
                token="token-expirado",
            )

        self.assertEqual(respuesta.status_code, 400)
        self.assertContains(
            respuesta,
            "venció o ya fue utilizado",
            status_code=400,
        )
        self.assertEqual(mail.outbox, [])

    def test_turnstile_no_disponible_fail_closed(self):
        with patch(
            "apps.acceso.views.verificar_turnstile",
            return_value=TurnstileResult(
                False,
                "unavailable",
                retryable=True,
            ),
        ):
            respuesta = self.solicitar(
                self.usuario.email,
                token="token-caido",
            )

        self.assertEqual(respuesta.status_code, 503)
        self.assertContains(
            respuesta,
            "no está disponible temporalmente",
            status_code=503,
        )
        self.assertContains(
            respuesta,
            'value="autorizado@example.com"',
            status_code=503,
        )
        self.assertEqual(mail.outbox, [])

    def test_turnstile_token_reutilizado_bloqueado(self):
        self.solicitar(
            self.usuario.email,
            token="token-repetido",
        )
        respuesta = self.solicitar(
            self.usuario.email,
            token="token-repetido",
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertContains(
            respuesta,
            "venció o ya fue utilizado",
            status_code=400,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(
            MagicLinkRequest.objects.filter(
                blocked_reason=MagicLinkRequest.REASON_TURNSTILE_DUPLICATE,
            ).exists()
        )

    def test_limite_diario_global(self):
        with self.settings(
            MAGIC_LINK_DAILY_GLOBAL_LIMIT=1,
            MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=10,
            MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=0,
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=100,
        ):
            self.solicitar(self.usuario.email)
            respuesta = self.solicitar(self.usuario.email)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(
            MagicLinkRequest.objects.filter(
                blocked_reason=MagicLinkRequest.REASON_DAILY_GLOBAL,
            ).exists()
        )

    def test_limite_diario_por_correo(self):
        with self.settings(
            MAGIC_LINK_DAILY_GLOBAL_LIMIT=10,
            MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=1,
            MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=0,
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=100,
        ):
            self.solicitar(self.usuario.email)
            self.solicitar(self.usuario.email)

        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(
            MagicLinkRequest.objects.filter(
                blocked_reason=MagicLinkRequest.REASON_DAILY_EMAIL,
            ).exists()
        )

    def test_cooldown_y_recuperacion(self):
        with self.settings(
            MAGIC_LINK_DAILY_GLOBAL_LIMIT=10,
            MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=10,
            MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=120,
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=100,
        ):
            self.solicitar(self.usuario.email)
            respuesta = self.solicitar(self.usuario.email)

            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(len(mail.outbox), 1)

            cuota = MagicLinkQuota.objects.get(
                day=timezone.localdate(),
                email=self.usuario.email,
            )
            cuota.last_attempt_at = timezone.now() - timedelta(
                seconds=121
            )
            cuota.save(update_fields=["last_attempt_at"])

            self.solicitar(self.usuario.email)

        self.assertEqual(len(mail.outbox), 2)
        self.assertTrue(
            MagicLinkRequest.objects.filter(
                blocked_reason=MagicLinkRequest.REASON_COOLDOWN,
            ).exists()
        )

    def test_cuota_diaria_se_reinicia_al_dia_siguiente(self):
        with self.settings(
            MAGIC_LINK_DAILY_GLOBAL_LIMIT=1,
            MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=10,
            MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=0,
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=100,
        ):
            self.solicitar(self.usuario.email)
            self.solicitar(self.usuario.email)
            self.assertEqual(len(mail.outbox), 1)

            with patch(
                "apps.acceso.limites.timezone.localdate",
                return_value=timezone.localdate() + timedelta(days=1),
            ):
                self.solicitar(self.usuario.email)

        self.assertEqual(len(mail.outbox), 2)

    def test_fallo_mailgun_no_consume_cuota(self):
        with patch(
            "apps.acceso.views.EmailMessage.send",
            side_effect=RuntimeError("fallo de Mailgun"),
        ):
            respuesta = self.solicitar(self.usuario.email)

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(
            respuesta,
            "Si el correo está registrado y autorizado",
        )
        self.assertEqual(mail.outbox, [])
        self.assertFalse(MagicLinkToken.objects.exists())

        solicitud = MagicLinkRequest.objects.get()
        self.assertEqual(
            solicitud.status,
            MagicLinkRequest.STATUS_FAILED,
        )
        self.assertFalse(solicitud.sent)

        cuota = MagicLinkQuota.objects.get(
            day=timezone.localdate(),
            email=self.usuario.email,
        )
        self.assertEqual(cuota.reserved, 0)
        self.assertEqual(cuota.accepted, 0)


@override_settings(
    TRUSTED_PROXY_IPS=["10.0.0.0/8", "2001:db8::/32"],
)
class ClientIpTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def _ip(self, remote, forwarded=None):
        extra = {"REMOTE_ADDR": remote}
        if forwarded is not None:
            extra["HTTP_X_FORWARDED_FOR"] = forwarded
        request = self.factory.get("/", **extra)
        return _client_ip(request)

    def test_remote_confiable_usa_xff(self):
        self.assertEqual(
            self._ip("10.0.0.5", "203.0.113.9"),
            "203.0.113.9",
        )

    def test_remote_no_confiable_ignora_xff(self):
        self.assertEqual(
            self._ip("198.51.100.10", "203.0.113.9"),
            "198.51.100.10",
        )

    def test_cadena_salta_proxies_confiables(self):
        self.assertEqual(
            self._ip(
                "10.0.0.2",
                "203.0.113.9, 2001:db8::4, 10.0.0.7",
            ),
            "203.0.113.9",
        )

    def test_toma_ultima_ip_no_confiable_ante_spoof(self):
        self.assertEqual(
            self._ip("10.0.0.2", "192.0.2.99, 203.0.113.9"),
            "203.0.113.9",
        )

    def test_ipv6_confiable_y_cliente(self):
        self.assertEqual(
            self._ip("2001:db8::10", "2001:db9::25"),
            "2001:db9::25",
        )

    def test_ipv4_mapeada_en_ipv6(self):
        self.assertEqual(
            self._ip("::ffff:10.0.0.2", "203.0.113.9"),
            "203.0.113.9",
        )

    def test_xff_invalido_usa_remote(self):
        self.assertEqual(
            self._ip("10.0.0.2", "no-es-ip"),
            "10.0.0.2",
        )


@override_settings(**MAGIC_SETTINGS)
class MagicLinkConcurrentTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        mail.outbox = []
        self._turnstile = patch(
            "apps.acceso.views.verificar_turnstile",
            return_value=TurnstileResult(ok=True, reason="ok"),
        )
        self._turnstile.start()
        self.addCleanup(self._turnstile.stop)

        self.usuario = User.objects.create_user(
            "concurrente",
            email="concurrente@example.com",
            password="x",
        )
        self.usuario.user_permissions.add(
            Permission.objects.get(codename="view_seccion")
        )

    def extraer_token(self):
        cuerpo = mail.outbox[-1].body
        coincidencia = re.search(
            r"/login/enlace/(?:\?[^#]*)?#([A-Za-z0-9_\-]+)",
            cuerpo,
        )
        self.assertIsNotNone(coincidencia)
        return coincidencia.group(1)

    def test_canje_simultaneo_solo_uno_gana(self):
        self.client.post(
            reverse("login"),
            {"email": self.usuario.email},
        )
        token = self.extraer_token()

        barrera = threading.Barrier(2, timeout=10)
        resultados = []

        def canjear():
            close_old_connections()
            cliente = Client()
            try:
                barrera.wait()
                respuesta = cliente.post(
                    reverse("magic_link_redeem"),
                    {"token": token},
                )
                resultados.append(respuesta.status_code)
            except Exception as exc:
                resultados.append(type(exc).__name__)
            finally:
                close_old_connections()

        hilos = [
            threading.Thread(target=canjear)
            for _ in range(2)
        ]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(timeout=15)

        self.assertEqual(sorted(resultados), [302, 400])
        self.assertIsNotNone(MagicLinkToken.objects.get().used_at)

    def test_limite_diario_concurrente_solo_uno_gana(self):
        with self.settings(
            MAGIC_LINK_DAILY_GLOBAL_LIMIT=1,
            MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=10,
            MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=0,
            MAGIC_LINK_MAX_PER_EMAIL=10,
            MAGIC_LINK_MAX_PER_IP=100,
        ):
            barrera = threading.Barrier(2, timeout=10)
            resultados = []

            def solicitar():
                close_old_connections()
                cliente = Client()
                try:
                    barrera.wait()
                    respuesta = cliente.post(
                        reverse("login"),
                        {"email": self.usuario.email},
                    )
                    resultados.append(respuesta.status_code)
                except Exception as exc:
                    resultados.append(type(exc).__name__)
                finally:
                    close_old_connections()

            hilos = [
                threading.Thread(target=solicitar)
                for _ in range(2)
            ]
            for hilo in hilos:
                hilo.start()
            for hilo in hilos:
                hilo.join(timeout=15)

        self.assertEqual(resultados, [200, 200])
        self.assertEqual(
            MagicLinkRequest.objects.filter(
                status=MagicLinkRequest.STATUS_ACCEPTED,
            ).count(),
            1,
        )
        self.assertEqual(
            MagicLinkRequest.objects.filter(
                blocked_reason=MagicLinkRequest.REASON_DAILY_GLOBAL,
            ).count(),
            1,
        )
        self.assertEqual(len(mail.outbox), 1)


@override_settings(
    CSRF_COOKIE_SECURE=False,
    SESSION_COOKIE_SECURE=False,
)
class CartografiaAccessTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tempdir = tempfile.TemporaryDirectory()
        cls._media_override = override_settings(
            MEDIA_ROOT=cls._tempdir.name
        )
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._media_override.disable()
        cls._tempdir.cleanup()
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        cls.entidad = Entidad.objects.create(
            entidad=29,
            nombre="TLAXCALA",
        )
        cls.distrito = Distrito.objects.create(
            entidad=cls.entidad,
            distrito=1,
            tipo=1,
            cabecera="",
        )
        cls.distrito_local = DistritoLocal.objects.create(
            entidad=cls.entidad,
            distrito_local=1,
            cabecera="",
        )
        cls.municipio = Municipio.objects.create(
            entidad=cls.entidad,
            municipio=1,
            nombre="MUNICIPIO",
        )
        cls.seccion = Seccion.objects.create(
            entidad=cls.entidad,
            distrito=cls.distrito,
            distrito_l=cls.distrito_local,
            municipio=cls.municipio,
            seccion=1,
            tipo=1,
        )

        cls.permiso_seccion = Permission.objects.get(
            codename="view_seccion"
        )
        cls.permiso_pusinex = Permission.objects.get(
            codename="view_pusinex"
        )
        cls.permiso_paquetes = Permission.objects.get(
            codename="generate_pusinex_packages"
        )

        cls.lector = User.objects.create_user(
            "lector",
            email="lector@example.com",
            password="x",
        )
        cls.lector.user_permissions.add(
            cls.permiso_seccion,
            cls.permiso_pusinex,
        )

        cls.paquetes = User.objects.create_user(
            "paquetes",
            email="paquetes@example.com",
            password="x",
        )
        cls.paquetes.user_permissions.add(
            cls.permiso_seccion,
            cls.permiso_pusinex,
            cls.permiso_paquetes,
        )

        cls.sin_permiso = User.objects.create_user(
            "sinpermiso_cartografia",
            email="sinpermiso-cartografia@example.com",
            password="x",
        )

    def setUp(self):
        media = Path(self._tempdir.name)
        for ruta in (
            media / "pusinex" / "pusis" / "0001.pdf",
            media / "pusinex" / "distrito" / "01.pdf",
            media / "pusinex" / "municipio" / "001.pdf",
        ):
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_bytes(b"%PDF-1.4\n%%EOF\n")

        Pusinex.objects.create(
            seccion=self.seccion,
            f_act=date(2026, 1, 1),
            hojas=1,
            archivo=SimpleUploadedFile(
                "plano.pdf",
                b"%PDF-1.4\n%%EOF\n",
                content_type="application/pdf",
            ),
            user=self.lector,
        )

    def test_anonimo_redirige_a_login(self):
        for url in (
            reverse("cartografia:index"),
            reverse("cartografia:comunidad_datos", args=[249]),
            reverse("cartografia:seccion_pdf_psi", args=[1]),
            reverse("cartografia:seccion_pdf_pusinex", args=[1]),
            reverse("cartografia:municipio_pdf", args=[1]),
            reverse("cartografia:distrito_pdf", args=[1]),
            reverse("cartografia:state_package"),
            reverse("cartografia:vnm2026_cobertura_package", args=[1]),
        ):
            respuesta = self.client.get(url)
            self.assertEqual(respuesta.status_code, 302, url)
            self.assertTrue(
                respuesta.url.startswith("/login/?next="),
                url,
            )

    def test_anonimo_media_pusinex_redirige(self):
        respuesta = self.client.get(
            "/media/pusinex/pusinex/plano.pdf"
        )
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.url.startswith("/login/?next="))

    def test_media_directo_no_se_sirve_autenticado(self):
        self.client.force_login(self.lector)
        for ruta in (
            "/media/pusinex/pusis/0001.pdf",
            "/media/pusinex/pusinex/plano.pdf",
        ):
            respuesta = self.client.get(ruta)
            self.assertEqual(respuesta.status_code, 404, ruta)

    def test_login_publico_y_raiz_anonima(self):
        respuesta = self.client.get(reverse("login"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Cuadro de Mando Integral")

        respuesta = self.client.get("/")
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.url, reverse("login"))

    def test_sesion_vencida_muestra_aviso_especifico(self):
        self.client.force_login(self.lector)
        sesion = self.client.session
        sesion.set_expiry(timezone.now() - timedelta(seconds=1))
        sesion.save()

        respuesta = self.client.get(reverse("cartografia:index"))
        self.assertEqual(respuesta.status_code, 302)
        pantalla = self.client.get(respuesta.url)
        self.assertEqual(pantalla.status_code, 200)
        self.assertContains(
            pantalla,
            "Tu sesión terminó. Solicita un nuevo enlace para continuar",
        )

    def test_anonimo_sin_cookie_muestra_aviso_generico(self):
        cliente = Client()
        respuesta = cliente.get(reverse("cartografia:index"))
        self.assertEqual(respuesta.status_code, 302)
        pantalla = cliente.get(respuesta.url)
        self.assertEqual(pantalla.status_code, 200)
        self.assertContains(
            pantalla,
            "Solicita un enlace para continuar",
        )
        self.assertNotContains(pantalla, "Tu sesión terminó")

    def test_usuario_sin_permisos_no_accede_al_admin(self):
        self.client.force_login(self.sin_permiso)
        with self.settings(DEBUG=False, ALLOWED_HOSTS=["testserver"]):
            respuesta = self.client.get("/admin/")
        self.assertEqual(respuesta.status_code, 404)

    def test_admin_sin_sesion_es_404_igual_que_ruta_inexistente(self):
        with self.settings(DEBUG=False, ALLOWED_HOSTS=["testserver"]):
            admin = self.client.get("/admin/")
            inexistente = self.client.get("/esta-ruta-no-existe/")

        self.assertEqual(admin.status_code, 404)
        self.assertEqual(inexistente.status_code, 404)
        self.assertEqual(admin.content, inexistente.content)
        self.assertContains(admin, "Página no encontrada", status_code=404)
        self.assertNotContains(admin, "Django", status_code=404)
        self.assertNotContains(admin, "Traceback", status_code=404)

    def test_admin_con_sesion_admin_sigue_accesible(self):
        administrador = User.objects.create_superuser(
            "admin_prueba",
            email="admin-prueba@example.com",
            password="x",
        )
        self.client.force_login(administrador)
        with self.settings(DEBUG=False, ALLOWED_HOSTS=["testserver"]):
            respuesta = self.client.get("/admin/")
        self.assertEqual(respuesta.status_code, 200)

    def test_encabezados_hsts_csp_y_cookies(self):
        with self.settings(
            DEBUG=False,
            ALLOWED_HOSTS=["testserver"],
            SESSION_COOKIE_SECURE=True,
            CSRF_COOKIE_SECURE=True,
        ):
            respuesta = self.client.get(
                reverse("login"),
                secure=True,
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn(
            "max-age=31536000",
            respuesta["Strict-Transport-Security"],
        )
        self.assertIn(
            "includeSubDomains",
            respuesta["Strict-Transport-Security"],
        )
        self.assertNotIn(
            "preload",
            respuesta["Strict-Transport-Security"],
        )
        self.assertIn("Content-Security-Policy", respuesta.headers)
        csp = respuesta["Content-Security-Policy"]
        self.assertIn("basemaps.cartocdn.com", csp)
        self.assertIn("https://unpkg.com", csp)
        self.assertIn("https://maps.google.com", csp)
        self.assertIn("https://www.google.com", csp)
        self.assertIn("https://challenges.cloudflare.com", csp)
        self.assertIn(
            "script-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com "
            "https://cdn.jsdelivr.net https://cdnjs.cloudflare.com "
            "https://unpkg.com https://challenges.cloudflare.com",
            csp,
        )
        self.assertIn(
            "connect-src 'self' https://challenges.cloudflare.com",
            csp,
        )
        self.assertIn(
            "frame-src 'self' https://maps.google.com "
            "https://www.google.com https://challenges.cloudflare.com",
            csp,
        )
        self.assertNotIn("'unsafe-eval'", csp)
        self.assertNotIn("cdn.polyfill.io", csp)
        self.assertNotIn("code.jquery.com", csp)
        self.assertNotIn("ine.mx", csp)
        self.assertNotIn("efinf", csp)
        self.assertFalse(settings.CSP_REPORT_ONLY)
        csrf = respuesta.cookies.get(settings.CSRF_COOKIE_NAME)
        self.assertIsNotNone(csrf)
        self.assertTrue(csrf["secure"])
        self.assertTrue(csrf["httponly"])
        self.assertEqual(csrf["samesite"], "Lax")

    def test_rutas_de_detalle_con_barra_final_redirigen(self):
        self.client.force_login(self.lector)
        rutas = (
            "/cartografia/comunidades/1/",
            "/cartografia/zore/1/",
            "/cartografia/are/1/",
            "/cartografia/distrito-local/1/",
            "/cartografia/pusinex/1/",
            "/cartografia/seccion/1/",
            "/cartografia/municipio/1/",
            "/cartografia/distrito/1/",
        )
        for ruta in rutas:
            with self.subTest(ruta=ruta):
                respuesta = self.client.get(ruta)
                self.assertEqual(respuesta.status_code, 302)
                self.assertEqual(respuesta.url, ruta.rstrip("/"))

    def test_banner_sesion_muestra_usuario_sin_dominio(self):
        from core.templatetags.navbar_tags import navbar_identity

        usuario = User(
            username="toledano.mx",
            email="toledano.mx@gmail.com",
        )
        identidad = navbar_identity(usuario)
        self.assertEqual(identidad["name"], "toledano")
        self.assertNotIn("toledano.mx", identidad["name"])

    def test_sin_permiso_descargas_y_pdfs_403(self):
        self.client.force_login(self.sin_permiso)
        for url in (
            reverse("cartografia:administration"),
            reverse("cartografia:state_package"),
            reverse("cartografia:vnm2026_cobertura_package", args=[1]),
            reverse("cartografia:seccion_pdf_psi", args=[1]),
            reverse("cartografia:seccion_pdf_pusinex", args=[1]),
            reverse("cartografia:municipio_pdf", args=[1]),
            reverse("cartografia:distrito_pdf", args=[1]),
        ):
            respuesta = self.client.get(url)
            self.assertEqual(respuesta.status_code, 403, url)

    def test_lector_pdfs_protegidos(self):
        self.client.force_login(self.lector)
        for url in (
            reverse("cartografia:seccion_pdf_psi", args=[1]),
            reverse("cartografia:seccion_pdf_pusinex", args=[1]),
            reverse("cartografia:municipio_pdf", args=[1]),
            reverse("cartografia:distrito_pdf", args=[1]),
        ):
            respuesta = self.client.get(url)
            self.assertEqual(respuesta.status_code, 200, url)
            self.assertEqual(
                respuesta["Content-Type"],
                "application/pdf",
                url,
            )
            self.assertEqual(
                respuesta["Cache-Control"],
                "no-store",
                url,
            )

    def test_pdf_con_debug_false(self):
        self.client.force_login(self.lector)
        with self.settings(DEBUG=False):
            respuesta = self.client.get(
                reverse("cartografia:seccion_pdf_psi", args=[1])
            )
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "application/pdf")

    def test_paquete_estatal_requiere_permiso(self):
        self.client.force_login(self.sin_permiso)
        respuesta = self.client.get(
            reverse("cartografia:state_package")
        )
        self.assertEqual(respuesta.status_code, 403)

    def test_generar_paquetes_requiere_permiso(self):
        self.client.force_login(self.sin_permiso)
        respuesta = self.client.post(
            reverse("cartografia:generate_packages")
        )
        self.assertEqual(respuesta.status_code, 403)

    def test_paquete_estatal_con_permiso(self):
        package_dir = (
            Path(self._tempdir.name) / "pusinex" / "paquetes"
        )
        package_dir.mkdir(parents=True, exist_ok=True)
        package_path = package_dir / "29_pusinex_estatal.zip"
        package_path.write_bytes(
            b"PK\x05\x06" + b"\0" * 18
        )

        self.client.force_login(self.paquetes)
        with patch.object(
            cartografia_views,
            "PACKAGE_DIRECTORY",
            package_dir,
        ):
            respuesta = self.client.get(
                reverse("cartografia:state_package")
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta["Content-Type"],
            "application/zip",
        )
