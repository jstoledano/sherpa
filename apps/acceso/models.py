from django.conf import settings
from django.db import models


class MagicLinkRequest(models.Model):
    STATUS_BLOCKED = "blocked"
    STATUS_ATTEMPTED = "attempted"
    STATUS_ACCEPTED = "accepted"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_BLOCKED, "Bloqueada"),
        (STATUS_ATTEMPTED, "Intentada"),
        (STATUS_ACCEPTED, "Aceptada"),
        (STATUS_FAILED, "Fallida"),
    ]

    REASON_TURNSTILE_INVALID = "turnstile_invalid"
    REASON_TURNSTILE_EXPIRED = "turnstile_expired"
    REASON_TURNSTILE_DUPLICATE = "turnstile_duplicate"
    REASON_TURNSTILE_UNAVAILABLE = "turnstile_unavailable"
    REASON_RATE_LIMIT_EMAIL = "rate_limit_email"
    REASON_RATE_LIMIT_IP = "rate_limit_ip"
    REASON_DAILY_GLOBAL = "daily_global"
    REASON_DAILY_EMAIL = "daily_email"
    REASON_COOLDOWN = "cooldown"
    REASON_NOT_AUTHORIZED = "not_authorized"
    BLOCKED_REASON_CHOICES = [
        (REASON_TURNSTILE_INVALID, "Turnstile inválido"),
        (REASON_TURNSTILE_EXPIRED, "Turnstile vencido o reutilizado"),
        (REASON_TURNSTILE_DUPLICATE, "Turnstile duplicado"),
        (REASON_TURNSTILE_UNAVAILABLE, "Turnstile no disponible"),
        (REASON_RATE_LIMIT_EMAIL, "Límite por correo"),
        (REASON_RATE_LIMIT_IP, "Límite por IP"),
        (REASON_DAILY_GLOBAL, "Límite diario global"),
        (REASON_DAILY_EMAIL, "Límite diario por correo"),
        (REASON_COOLDOWN, "Enfriamiento por correo"),
        (REASON_NOT_AUTHORIZED, "Correo no autorizado"),
    ]

    email = models.EmailField(db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="magic_link_requests",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    sent = models.BooleanField(default=False)
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_BLOCKED,
        db_index=True,
    )
    blocked_reason = models.CharField(
        max_length=32,
        choices=BLOCKED_REASON_CHOICES,
        blank=True,
        default="",
    )
    turnstile_token_hash = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["email", "created_at"]),
            models.Index(fields=["ip", "created_at"]),
        ]

    def __str__(self):
        return f"{self.email} · {self.created_at:%Y-%m-%d %H:%M}"


class MagicLinkQuota(models.Model):
    day = models.DateField(db_index=True)
    email = models.EmailField(blank=True, default="", db_index=True)
    reserved = models.PositiveIntegerField(default=0)
    accepted = models.PositiveIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-day", "email"]
        constraints = [
            models.UniqueConstraint(
                fields=["day", "email"],
                name="acceso_quota_day_email_uniq",
            ),
        ]

    def __str__(self):
        destino = self.email or "global"
        return f"{self.day:%Y-%m-%d} · {destino}"


class MagicLinkToken(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="magic_link_tokens",
    )
    email = models.EmailField()
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)
    requested_ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.email} · {self.created_at:%Y-%m-%d %H:%M}"
