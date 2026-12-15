from django import template

register = template.Library()


def _sin_dominio(valor):
    valor = (valor or "").strip()
    if "@" in valor:
        valor = valor.split("@", 1)[0]
    nombre, separador, sufijo = valor.rpartition(".")
    if (
        separador
        and nombre
        and 2 <= len(sufijo) <= 3
        and sufijo.isalpha()
    ):
        valor = nombre
    return valor


@register.simple_tag
def navbar_identity(user):
    if not user or not getattr(user, "is_authenticated", False):
        return None

    name = (
        _sin_dominio(user.get_full_name())
        or _sin_dominio(user.get_username())
    )
    parts = [part for part in name.split() if part]
    initials = "".join(part[0] for part in parts[:2]).upper() or name[:1].upper()

    return {
        "name": name,
        "email": getattr(user, "email", "") or "",
        "initials": initials,
    }
