from django.shortcuts import render
from django.urls import reverse
from django.views.generic import RedirectView


class Index(RedirectView):
    pattern_name = "cartografia:index"
    permanent = False

    def get_redirect_url(self, *args, **kwargs):
        if not self.request.user.is_authenticated:
            return reverse("login")
        return super().get_redirect_url(*args, **kwargs)


def handler404(request, exception=None):
    return render(request, "404.html", status=404)
