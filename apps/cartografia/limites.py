import json

from django.contrib.gis.db.models.aggregates import Union
from django.core.serializers import serialize

from .models import LimiteLocalidad, Seccion


def _union_geometrias(seccion_ids):
    ids = list(seccion_ids)

    if not ids:
        return None

    return (
        Seccion.objects.filter(pk__in=ids)
        .aggregate(union=Union("geom"))["union"]
    )


def limites_para_seccion(seccion):
    if seccion.geom is None:
        return LimiteLocalidad.objects.none()

    return LimiteLocalidad.objects.filter(
        geom__intersects=seccion.geom,
    )


def limites_para_secciones(seccion_ids):
    geometria = _union_geometrias(seccion_ids)

    if geometria is None:
        return LimiteLocalidad.objects.none()

    return LimiteLocalidad.objects.filter(
        geom__intersects=geometria,
    )


def limites_para_comunidad(seccion_ids, secciones_diferenciadas):
    geometria_comunidad = _union_geometrias(seccion_ids)
    geometria_diferenciadas = _union_geometrias(secciones_diferenciadas)

    if geometria_comunidad is None or geometria_diferenciadas is None:
        return LimiteLocalidad.objects.none()

    return (
        LimiteLocalidad.objects.filter(
            geom__intersects=geometria_comunidad,
        ).filter(
            geom__intersects=geometria_diferenciadas,
        )
    )


def serializar_limites(queryset):
    limites = list(queryset)

    datos = json.loads(
        serialize(
            "geojson",
            limites,
            geometry_field="geom",
            fields=(
                "municipio",
                "localidad",
                "nombre",
                "id_bgd",
            ),
        )
    )

    por_id = {limite.pk: limite for limite in limites}

    for feature in datos["features"]:
        limite = por_id.get(int(feature["id"]))
        if limite is not None:
            feature["properties"]["clave"] = limite.clave

    return datos
