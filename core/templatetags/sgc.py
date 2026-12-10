import re

from django import template

register = template.Library()


@register.simple_tag
def active(request, pattern):
    if request is None:
        return ""
    return "active" if re.search(pattern, request.path) else ""
