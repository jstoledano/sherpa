from django.views.generic import RedirectView


class Index(RedirectView):
    pattern_name = "cartografia:index"
    permanent = False
