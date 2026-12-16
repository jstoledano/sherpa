from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.acceso.models import (
    MagicLinkQuota,
    MagicLinkRequest,
    MagicLinkToken,
)


class Command(BaseCommand):
    help = "Elimina solicitudes y tokens de acceso por correo antiguos."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dias",
            type=int,
            default=7,
            help="Antigüedad mínima en días para borrar registros.",
        )

    def handle(self, *args, **options):
        limite = timezone.now() - timedelta(days=options["dias"])

        tokens, _ = MagicLinkToken.objects.filter(
            expires_at__lt=limite
        ).delete()
        solicitudes, _ = MagicLinkRequest.objects.filter(
            created_at__lt=limite
        ).delete()
        cuotas, _ = MagicLinkQuota.objects.filter(
            day__lt=timezone.localdate(limite)
        ).delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Registros eliminados: {tokens} tokens, "
                f"{solicitudes} solicitudes, {cuotas} cuotas."
            )
        )
