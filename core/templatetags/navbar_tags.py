from django import template

register = template.Library()


@register.simple_tag
def navbar_identity(user):
    if not user or not getattr(user, "is_authenticated", False):
        return None

    name = user.get_full_name().strip() or user.get_username()
    parts = [part for part in name.split() if part]
    initials = "".join(part[0] for part in parts[:2]).upper() or name[:1].upper()

    return {
        "name": name,
        "email": getattr(user, "email", "") or "",
        "initials": initials,
    }
