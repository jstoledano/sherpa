from django.contrib import admin

from .models import MagicLinkQuota, MagicLinkRequest, MagicLinkToken


@admin.register(MagicLinkRequest)
class MagicLinkRequestAdmin(admin.ModelAdmin):
    list_display = (
        "email",
        "user",
        "ip",
        "created_at",
        "sent",
        "status",
        "blocked_reason",
    )
    search_fields = ("email",)
    readonly_fields = (
        "email",
        "ip",
        "user",
        "created_at",
        "sent",
        "status",
        "blocked_reason",
        "turnstile_token_hash",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(MagicLinkToken)
class MagicLinkTokenAdmin(admin.ModelAdmin):
    list_display = (
        "email",
        "user",
        "created_at",
        "expires_at",
        "used_at",
    )
    search_fields = ("email",)
    readonly_fields = (
        "user",
        "email",
        "created_at",
        "expires_at",
        "used_at",
        "requested_ip",
    )
    exclude = ("token_hash",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(MagicLinkQuota)
class MagicLinkQuotaAdmin(admin.ModelAdmin):
    list_display = (
        "day",
        "email",
        "reserved",
        "accepted",
        "last_attempt_at",
    )
    search_fields = ("email",)
    readonly_fields = (
        "day",
        "email",
        "reserved",
        "accepted",
        "last_attempt_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
