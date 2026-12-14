from django.contrib.gis.gdal import DataSource
from django.contrib.gis.geos import MultiPolygon
from django.db import transaction

from apps.cartografia.models import LimiteLocalidad, Municipio

from .registry import ruta_capa


def _int_or_none(value):
    if value in (None, ""):
        return None
    return int(value)


def _int_or_zero(value):
    if value in (None, ""):
        return 0
    return int(value)


def _as_multipolygon(geom):
    geom.srid = 32614
    if geom.geom_type == "Polygon":
        geom = MultiPolygon(geom)
        geom.srid = 32614
    return geom


def _combinar(geoms):
    if len(geoms) == 1:
        return geoms[0]

    combinada = geoms[0]

    for geom in geoms[1:]:
        combinada = combinada.union(geom)

    if combinada.geom_type == "Polygon":
        combinada = MultiPolygon(combinada)
        combinada.srid = 32614

    return combinada


def actualizar_limite_localidad(raiz_bged):
    shape = ruta_capa(
        raiz_bged,
        "limite_localidad",
    )

    ds = DataSource(str(shape))
    layer = ds[0]

    municipios = {
        municipio.municipio: municipio
        for municipio in Municipio.objects.all()
    }

    agrupados = {}

    for feature in layer:
        municipio_id = int(feature.get("municipio"))
        localidad_id = int(feature.get("localidad"))
        clave = (municipio_id, localidad_id)

        nombre = str(feature.get("nombre") or "").strip()
        id_bgd = _int_or_none(feature.get("id"))
        tipo = _int_or_zero(feature.get("tipo"))
        cabecera = _int_or_zero(feature.get("cabecera"))
        control = _int_or_zero(feature.get("control"))
        geom = _as_multipolygon(feature.geom.geos)

        grupo = agrupados.setdefault(
            clave,
            {
                "municipio_id": municipio_id,
                "localidad": localidad_id,
                "nombre": nombre,
                "id_bgd": id_bgd,
                "tipo": tipo,
                "cabecera": cabecera,
                "control": control,
                "geoms": [],
            },
        )

        if nombre and not grupo["nombre"]:
            grupo["nombre"] = nombre

        if grupo["id_bgd"] is None and id_bgd is not None:
            grupo["id_bgd"] = id_bgd

        grupo["geoms"].append(geom)

    resultado = {
        "insertados": 0,
        "actualizados": 0,
        "eliminados": 0,
        "sin_cambios": 0,
    }

    actuales = {
        (limite.municipio_id, limite.localidad): limite
        for limite in LimiteLocalidad.objects.all()
    }
    claves_bgd = set(agrupados)

    with transaction.atomic():
        for clave, grupo in agrupados.items():
            municipio = municipios.get(grupo["municipio_id"])

            if municipio is None:
                raise ValueError(
                    f"El municipio {grupo['municipio_id']} "
                    "no existe en la base de datos."
                )

            geom = _combinar(grupo["geoms"])
            limite = actuales.get(clave)

            if limite is None:
                LimiteLocalidad.objects.create(
                    id_bgd=grupo["id_bgd"],
                    municipio=municipio,
                    localidad=grupo["localidad"],
                    nombre=grupo["nombre"],
                    tipo=grupo["tipo"],
                    cabecera=grupo["cabecera"],
                    control=grupo["control"],
                    geom=geom,
                )
                resultado["insertados"] += 1
                continue

            cambios = False

            for campo, valor in (
                ("id_bgd", grupo["id_bgd"]),
                ("nombre", grupo["nombre"]),
                ("tipo", grupo["tipo"]),
                ("cabecera", grupo["cabecera"]),
                ("control", grupo["control"]),
            ):
                if getattr(limite, campo) != valor:
                    setattr(limite, campo, valor)
                    cambios = True

            if limite.municipio_id != municipio.pk:
                limite.municipio = municipio
                cambios = True

            if limite.geom is None or not limite.geom.equals_exact(
                geom,
                0.0,
            ):
                limite.geom = geom
                cambios = True

            if cambios:
                limite.save(
                    update_fields=[
                        "id_bgd",
                        "municipio",
                        "nombre",
                        "tipo",
                        "cabecera",
                        "control",
                        "geom",
                    ]
                )
                resultado["actualizados"] += 1
            else:
                resultado["sin_cambios"] += 1

        ids_a_eliminar = [
            limite.pk
            for clave, limite in actuales.items()
            if clave not in claves_bgd
        ]

        if ids_a_eliminar:
            resultado["eliminados"] = len(ids_a_eliminar)
            LimiteLocalidad.objects.filter(
                pk__in=ids_a_eliminar
            ).delete()

    return resultado
