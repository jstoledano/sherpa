import json

from django.conf import settings
from django.core.paginator import Paginator
from django.core.serializers import serialize
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_GET
from django.views.generic import DetailView, TemplateView

from .comunidades import (
    SIN_COMUNIDAD,
    TIPOS_ELECCION,
    catalogo_comunidades,
    clasificar_secciones,
    estadisticas_catalogo,
    resumen_comunidad,
    resumen_seccion,
    resumen_secciones,
)
from .limites import limites_para_comunidad, serializar_limites
from .models import Comunidad, Distrito, Localidad, Manzana, Municipio, Seccion


def _entero(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def _querystring(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


def _catalogo():
    return {
        fila["id_comunidad"]: fila
        for fila in Comunidad.objects.values(
            "id_comunidad", "nombre", "tipo_eleccion"
        )
    }


def _props_comunidad(id_comunidad, catalogo):
    datos = catalogo.get(id_comunidad)
    tipo = datos["tipo_eleccion"] if datos else None
    return {
        "id_comunidad": id_comunidad,
        "comunidad": (
            datos["nombre"] if datos else f"Comunidad {id_comunidad}"
        ),
        "tipo_eleccion": tipo,
        "tipo_display": TIPOS_ELECCION.get(tipo, "Sin catálogo"),
        "sin_comunidad": id_comunidad == SIN_COMUNIDAD,
        "url_comunidad": (
            reverse("cartografia:comunidad", args=[id_comunidad])
            if id_comunidad != SIN_COMUNIDAD and datos
            else ""
        ),
    }


def _serializar_manzanas(queryset, catalogo):
    manzanas = list(
        queryset.filter(geom__isnull=False).only(
            "id",
            "seccion_id",
            "localidad",
            "manzana",
            "id_comunidad",
            "padron",
            "lista_nominal",
            "geom",
        )
    )
    datos = json.loads(
        serialize(
            "geojson",
            manzanas,
            geometry_field="geom",
            fields=(
                "localidad",
                "manzana",
                "id_comunidad",
                "padron",
                "lista_nominal",
            ),
        )
    )
    por_id = {manzana.pk: manzana for manzana in manzanas}
    sin_catalogo = set()

    for feature in datos["features"]:
        manzana = por_id.get(int(feature["id"]))
        if manzana is None:
            continue
        if manzana.id_comunidad not in catalogo:
            sin_catalogo.add(manzana.id_comunidad)
        feature["properties"].update(
            {
                **_props_comunidad(manzana.id_comunidad, catalogo),
                "seccion": manzana.seccion_id,
                "localidad": manzana.localidad,
                "manzana": manzana.manzana,
                "padron": manzana.padron,
                "lista_nominal": manzana.lista_nominal,
            }
        )

    return datos, sin_catalogo


def _serializar_localidades(queryset, catalogo):
    localidades = list(
        queryset.filter(geom__isnull=False).only(
            "id",
            "seccion_id",
            "localidad",
            "nombre",
            "id_comunidad",
            "padron",
            "lista_nominal",
            "geom",
        )
    )
    datos = json.loads(
        serialize(
            "geojson",
            localidades,
            geometry_field="geom",
            fields=(
                "localidad",
                "nombre",
                "id_comunidad",
                "padron",
                "lista_nominal",
            ),
        )
    )
    por_id = {localidad.pk: localidad for localidad in localidades}
    sin_catalogo = set()

    for feature in datos["features"]:
        localidad = por_id.get(int(feature["id"]))
        if localidad is None:
            continue
        if localidad.id_comunidad not in catalogo:
            sin_catalogo.add(localidad.id_comunidad)
        feature["properties"].update(
            {
                **_props_comunidad(localidad.id_comunidad, catalogo),
                "seccion": localidad.seccion_id,
                "localidad": localidad.localidad,
                "nombre": localidad.nombre,
                "padron": localidad.padron,
                "lista_nominal": localidad.lista_nominal,
            }
        )

    return datos, sin_catalogo


def _serializar_secciones(secciones):
    return json.loads(
        serialize(
            "geojson",
            list(secciones),
            geometry_field="geom",
            fields=("seccion", "distrito", "municipio", "tipo"),
        )
    )


def _serializar_municipios(municipios):
    return json.loads(
        serialize(
            "geojson",
            list(municipios),
            geometry_field="geom",
            fields=("municipio", "nombre"),
        )
    )


def _payload(manzanas_qs, localidades_qs, resumen, catalogo):
    manzanas, sin_catalogo_m = _serializar_manzanas(manzanas_qs, catalogo)
    localidades, sin_catalogo_l = _serializar_localidades(
        localidades_qs, catalogo
    )
    return {
        "manzanas": manzanas,
        "localidades": localidades,
        "resumen": resumen,
        "avisos": {
            "sin_geometria": (
                manzanas_qs.filter(geom__isnull=True).count()
                + localidades_qs.filter(geom__isnull=True).count()
            ),
            "sin_catalogo": sorted(sin_catalogo_m | sin_catalogo_l),
        },
    }


class ComunidadIndex(TemplateView):
    template_name = "cartografia/comunidad_index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        q = self.request.GET.get("q", "").strip()
        tipo = _entero(self.request.GET.get("tipo"))
        municipio = _entero(self.request.GET.get("municipio"))
        orden = self.request.GET.get("orden", "id_comunidad")

        if tipo not in TIPOS_ELECCION:
            tipo = None

        filas = catalogo_comunidades(
            q=q or None,
            tipo=tipo,
            municipio=municipio,
            orden=orden,
        )
        paginador = Paginator(filas, 25)
        pagina = paginador.get_page(self.request.GET.get("page"))

        context.update(
            {
                "estadisticas": estadisticas_catalogo(),
                "pagina": pagina,
                "total": paginador.count,
                "q": q,
                "tipo": tipo,
                "municipio": municipio,
                "orden": orden,
                "municipios": Municipio.objects.order_by("nombre").values(
                    "municipio", "nombre"
                ),
                "tipos": TIPOS_ELECCION,
                "querystring": _querystring(self.request),
            }
        )
        return context


class ComunidadDetail(DetailView):
    model = Comunidad
    context_object_name = "comunidad"
    template_name = "cartografia/comunidad_detail.html"

    def get_queryset(self):
        return super().get_queryset().exclude(id_comunidad=SIN_COMUNIDAD)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        datos = resumen_comunidad(self.object.pk)

        context.update(
            {
                "datos": datos,
                "datos_url": reverse(
                    "cartografia:comunidad_datos",
                    args=[self.object.pk],
                ),
                "carto_basemaps_api_key": settings.CARTO_BASEMAPS_API_KEY,
            }
        )
        return context


class ComunidadesListados(TemplateView):
    template_name = "cartografia/comunidades_listados.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        distrito = _entero(self.request.GET.get("distrito"))
        municipio = _entero(self.request.GET.get("municipio"))
        seccion = _entero(self.request.GET.get("seccion"))
        composicion = self.request.GET.get("composicion", "todos")

        resumenes = clasificar_secciones(
            distrito=distrito,
            municipio=municipio,
        )
        filas = [r for r in resumenes if r["requiere_diferenciados"]]

        if composicion == "multiples":
            filas = [r for r in filas if r["constitucionales_multiples"]]
        elif composicion == "con_uyc":
            filas = [r for r in filas if r["usos_count"] > 0]
        elif composicion == "con_999":
            filas = [r for r in filas if r["sin_comunidad"]]
        elif composicion == "mas_de_cuatro":
            filas = [
                r for r in resumenes
                if r["mas_de_cuatro"] and r["constitucionales_count"] >= 1
            ]

        if seccion is not None:
            filas = [r for r in filas if r["seccion"]["id"] == seccion]

        context.update(
            {
                "filas": filas,
                "total": len(filas),
                "distrito": distrito,
                "municipio": municipio,
                "seccion": seccion,
                "composicion": composicion,
                "distritos": Distrito.objects.order_by("distrito"),
                "municipios": Municipio.objects.order_by("nombre").values(
                    "municipio", "nombre"
                ),
            }
        )
        return context


@require_GET
def comunidad_seccion_datos(request, pk):
    seccion = get_object_or_404(Seccion, pk=pk)
    catalogo = _catalogo()
    manzanas = Manzana.objects.filter(seccion_id=pk).order_by(
        "localidad", "manzana"
    )
    localidades = Localidad.objects.filter(seccion_id=pk).order_by(
        "localidad"
    )
    resumen = resumen_seccion(pk)

    payload = _payload(manzanas, localidades, resumen, catalogo)
    payload["seccion"] = {
        "id": seccion.seccion,
        "distrito": seccion.distrito_id,
        "municipio": seccion.municipio_id,
        "pe": seccion.pe,
        "ln": seccion.ln,
    }
    return JsonResponse(
        payload,
        json_dumps_params={"ensure_ascii": False},
    )


@require_GET
def comunidad_datos(request, pk):
    comunidad = get_object_or_404(
        Comunidad.objects.exclude(id_comunidad=SIN_COMUNIDAD),
        pk=pk,
    )
    catalogo = _catalogo()
    manzanas = Manzana.objects.filter(id_comunidad=pk).order_by(
        "seccion_id", "localidad", "manzana"
    )
    localidades = Localidad.objects.filter(id_comunidad=pk).order_by(
        "seccion_id", "localidad"
    )

    seccion_ids = set(
        manzanas.values_list("seccion_id", flat=True)
    ) | set(localidades.values_list("seccion_id", flat=True))
    secciones = Seccion.objects.filter(pk__in=seccion_ids).select_related(
        "municipio"
    )
    municipio_ids = {s.municipio_id for s in secciones}
    municipios = Municipio.objects.filter(municipio__in=municipio_ids)

    datos = resumen_comunidad(comunidad.pk)

    diferenciadas_comunidad = {
        fila["seccion"]["id"]
        for fila in datos["secciones"]
        if fila["requiere_diferenciados"]
    }
    diferenciadas_global = {
        resumen["seccion"]["id"]
        for resumen in resumen_secciones()
        if resumen["requiere_diferenciados"]
    }
    limites_localidad = limites_para_comunidad(
        seccion_ids,
        diferenciadas_global,
    )

    payload = _payload(manzanas, localidades, datos["secciones"], catalogo)
    payload.update(
        {
            "comunidad": {
                "id_comunidad": comunidad.id_comunidad,
                "nombre": comunidad.nombre,
                "tipo_eleccion": comunidad.tipo_eleccion,
                "tipo_display": TIPOS_ELECCION.get(
                    comunidad.tipo_eleccion, "Sin catálogo"
                ),
            },
            "secciones": _serializar_secciones(secciones),
            "municipios_geojson": _serializar_municipios(municipios),
            "limites_localidad": serializar_limites(limites_localidad),
            "secciones_diferenciadas": sorted(diferenciadas_comunidad),
            "totales": datos["totales"],
            "municipios": datos["municipios"],
            "distritos": datos["distritos"],
            "fecha_corte": datos["fecha_corte"],
            "residual_pe": datos["residual_pe"],
            "residual_ln": datos["residual_ln"],
        }
    )
    return JsonResponse(
        payload,
        json_dumps_params={"ensure_ascii": False},
    )


@require_GET
def comunidad_vecinas(request, pk):
    get_object_or_404(
        Comunidad.objects.exclude(id_comunidad=SIN_COMUNIDAD),
        pk=pk,
    )
    catalogo = _catalogo()
    seccion_ids = set(
        Manzana.objects.filter(id_comunidad=pk).values_list(
            "seccion_id", flat=True
        )
    ) | set(
        Localidad.objects.filter(id_comunidad=pk).values_list(
            "seccion_id", flat=True
        )
    )
    manzanas = Manzana.objects.filter(
        seccion_id__in=seccion_ids
    ).exclude(id_comunidad=pk)
    datos, sin_catalogo = _serializar_manzanas(manzanas, catalogo)
    return JsonResponse(
        {
            "manzanas": datos,
            "avisos": {"sin_catalogo": sorted(sin_catalogo)},
        },
        json_dumps_params={"ensure_ascii": False},
    )
