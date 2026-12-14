from collections import defaultdict

from django.db.models import Count, Max, Q, Sum

from .models import Comunidad, Localidad, Manzana, Municipio, PelnResidualSeccion, Seccion

SIN_COMUNIDAD = 999
TIPOS_ELECCION = {
    1: "Voto Constitucional",
    2: "Usos y Costumbres",
    3: "Sin Comunidad",
}
TIPOS_BADGE = {
    1: "Voto Constitucional",
    2: "UyC",
    3: "Sin Comunidad",
}


def _filtros_unidades(seccion_ids=None, comunidad_ids=None):
    filtros = {}

    if seccion_ids is not None:
        seccion_ids = list(seccion_ids)
        if not seccion_ids:
            return None
        filtros["seccion_id__in"] = seccion_ids

    if comunidad_ids is not None:
        comunidad_ids = list(comunidad_ids)
        if not comunidad_ids:
            return None
        filtros["id_comunidad__in"] = comunidad_ids

    return filtros


def agregados_unidades(seccion_ids=None, comunidad_ids=None):
    """Agrega manzanas y localidades por (sección, comunidad) sin geometrías."""
    filtros = _filtros_unidades(seccion_ids, comunidad_ids)
    if filtros is None:
        return {}

    filas = {}

    for fila in (
        Manzana.objects.filter(**filtros)
        .values("seccion_id", "id_comunidad")
        .annotate(
            manzanas=Count("id"),
            pe=Sum("padron"),
            ln=Sum("lista_nominal"),
        )
    ):
        clave = (fila["seccion_id"], fila["id_comunidad"])
        filas[clave] = {
            "seccion_id": fila["seccion_id"],
            "id_comunidad": fila["id_comunidad"],
            "manzanas": fila["manzanas"] or 0,
            "localidades": 0,
            "pe": fila["pe"] or 0,
            "ln": fila["ln"] or 0,
        }

    for fila in (
        Localidad.objects.filter(**filtros)
        .values("seccion_id", "id_comunidad")
        .annotate(
            localidades=Count("id"),
            pe=Sum("padron"),
            ln=Sum("lista_nominal"),
        )
    ):
        clave = (fila["seccion_id"], fila["id_comunidad"])
        registro = filas.setdefault(
            clave,
            {
                "seccion_id": fila["seccion_id"],
                "id_comunidad": fila["id_comunidad"],
                "manzanas": 0,
                "localidades": 0,
                "pe": 0,
                "ln": 0,
            },
        )
        registro["localidades"] = fila["localidades"] or 0
        registro["pe"] += fila["pe"] or 0
        registro["ln"] += fila["ln"] or 0

    return filas


def _catalogo_comunidades():
    return {
        fila["id_comunidad"]: fila
        for fila in Comunidad.objects.values(
            "id_comunidad", "nombre", "tipo_eleccion"
        )
    }


def _info_comunidad(id_comunidad, catalogo):
    datos = catalogo.get(id_comunidad)

    if id_comunidad == SIN_COMUNIDAD:
        nombre = datos["nombre"] if datos else "Sin comunidad"
        tipo = datos["tipo_eleccion"] if datos else 3
        return {
            "id_comunidad": id_comunidad,
            "nombre": nombre,
            "tipo_eleccion": tipo,
            "tipo_display": TIPOS_ELECCION.get(tipo, "Sin Comunidad"),
            "tipo_badge": TIPOS_BADGE.get(tipo, "Sin Comunidad"),
            "es_sin_comunidad": True,
        }

    tipo = datos["tipo_eleccion"] if datos else None
    return {
        "id_comunidad": id_comunidad,
        "nombre": datos["nombre"] if datos else f"Comunidad {id_comunidad}",
        "tipo_eleccion": tipo,
        "tipo_display": TIPOS_ELECCION.get(tipo, "Sin catálogo"),
        "tipo_badge": TIPOS_BADGE.get(tipo, "Sin catálogo"),
        "es_sin_comunidad": False,
    }


def _residuales_por_seccion():
    corte = PelnResidualSeccion.objects.aggregate(
        corte=Max("fecha_corte")
    )["corte"]

    if corte is None:
        return {}, None

    filas = (
        PelnResidualSeccion.objects.filter(fecha_corte=corte)
        .values("seccion_id")
        .annotate(pe=Sum("padron"), ln=Sum("lista_nominal"))
    )
    return {
        fila["seccion_id"]: (fila["pe"] or 0, fila["ln"] or 0)
        for fila in filas
    }, corte


def _info_seccion(seccion):
    return {
        "id": seccion.seccion,
        "distrito": seccion.distrito_id,
        "municipio": seccion.municipio_id,
        "municipio_nombre": seccion.municipio.nombre,
        "tipo": seccion.tipo,
        "activa": seccion.activa,
    }


def resumen_secciones(seccion_ids=None, distrito=None, municipio=None):
    """Devuelve la clasificación electoral por sección."""
    secciones = Seccion.objects.select_related("distrito", "municipio")

    if seccion_ids is not None:
        secciones = secciones.filter(pk__in=list(seccion_ids))
    if distrito is not None:
        secciones = secciones.filter(distrito_id=distrito)
    if municipio is not None:
        secciones = secciones.filter(municipio_id=municipio)

    secciones = {s.seccion: s for s in secciones}
    if not secciones:
        return []

    unidades = agregados_unidades(seccion_ids=secciones.keys())
    residuales, corte = _residuales_por_seccion()
    catalogo = _catalogo_comunidades()

    por_seccion = defaultdict(list)
    for fila in unidades.values():
        por_seccion[fila["seccion_id"]].append(fila)

    resultado = []

    for seccion_id, seccion in secciones.items():
        filas = sorted(
            por_seccion.get(seccion_id, []),
            key=lambda fila: (
                fila["id_comunidad"] != SIN_COMUNIDAD,
                catalogo.get(fila["id_comunidad"], {}).get("tipo_eleccion") or 9,
                fila["id_comunidad"],
            ),
        )

        comunidades = [
            _info_comunidad(fila["id_comunidad"], catalogo) | {
                "manzanas": fila["manzanas"],
                "localidades": fila["localidades"],
                "pe": fila["pe"],
                "ln": fila["ln"],
            }
            for fila in filas
        ]

        ids = {fila["id_comunidad"] for fila in filas}
        constitucionales = [
            c["id_comunidad"] for c in comunidades if c["tipo_eleccion"] == 1
        ]
        usos_costumbres = [
            c["id_comunidad"] for c in comunidades if c["tipo_eleccion"] == 2
        ]

        pe_unidades = sum(fila["pe"] for fila in filas)
        ln_unidades = sum(fila["ln"] for fila in filas)
        pe_comunidades = sum(
            fila["pe"] for fila in filas if fila["id_comunidad"] != SIN_COMUNIDAD
        )
        ln_comunidades = sum(
            fila["ln"] for fila in filas if fila["id_comunidad"] != SIN_COMUNIDAD
        )
        pe_sin_comunidad = sum(
            fila["pe"] for fila in filas if fila["id_comunidad"] == SIN_COMUNIDAD
        )
        ln_sin_comunidad = sum(
            fila["ln"] for fila in filas if fila["id_comunidad"] == SIN_COMUNIDAD
        )
        residual_pe, residual_ln = residuales.get(seccion_id, (0, 0))

        grupos = len(ids)
        resultado.append(
            {
                "seccion": _info_seccion(seccion),
                "comunidades": comunidades,
                "grupos": grupos,
                "constitucionales": constitucionales,
                "usos_costumbres": usos_costumbres,
                "constitucionales_count": len(constitucionales),
                "usos_count": len(usos_costumbres),
                "sin_comunidad": SIN_COMUNIDAD in ids,
                "requiere_diferenciados": (
                    2 <= grupos <= 4 and len(constitucionales) >= 1
                ),
                "constitucionales_multiples": len(constitucionales) >= 2,
                "mas_de_cuatro": grupos > 4,
                "pe": seccion.pe,
                "ln": seccion.ln,
                "pe_unidades": pe_unidades,
                "ln_unidades": ln_unidades,
                "pe_comunidades": pe_comunidades,
                "ln_comunidades": ln_comunidades,
                "pe_sin_comunidad": pe_sin_comunidad,
                "ln_sin_comunidad": ln_sin_comunidad,
                "residual_pe": residual_pe,
                "residual_ln": residual_ln,
                "no_atribuible_pe": seccion.pe - pe_unidades - residual_pe,
                "no_atribuible_ln": seccion.ln - ln_unidades - residual_ln,
                "fecha_corte": corte,
            }
        )

    return sorted(
        resultado,
        key=lambda fila: (
            fila["seccion"]["distrito"],
            fila["seccion"]["municipio"],
            fila["seccion"]["id"],
        ),
    )


def resumen_seccion(seccion_id):
    filas = resumen_secciones(seccion_ids=[seccion_id])
    return filas[0] if filas else None


def clasificar_secciones(distrito=None, municipio=None):
    return resumen_secciones(distrito=distrito, municipio=municipio)


def estadisticas_catalogo():
    resumenes = resumen_secciones()
    reales = Comunidad.objects.exclude(id_comunidad=SIN_COMUNIDAD)

    return {
        "comunidades": reales.count(),
        "constitucionales": reales.filter(tipo_eleccion=1).count(),
        "usos_costumbres": reales.filter(tipo_eleccion=2).count(),
        "secciones_con_unidades": sum(1 for r in resumenes if r["grupos"] > 0),
        "secciones_con_comunidades": sum(
            1
            for r in resumenes
            if any(
                c["id_comunidad"] != SIN_COMUNIDAD
                for c in r["comunidades"]
            )
        ),
        "listados_diferenciados": sum(
            1 for r in resumenes if r["requiere_diferenciados"]
        ),
        "secciones_mas_de_cuatro": sum(
            1 for r in resumenes if r["mas_de_cuatro"]
        ),
    }


def catalogo_comunidades(q=None, tipo=None, municipio=None, orden="id_comunidad"):
    """Devuelve las comunidades reales con sus agregados territoriales."""
    comunidades = Comunidad.objects.exclude(id_comunidad=SIN_COMUNIDAD)

    if q:
        filtro = Q(nombre__icontains=q)
        if q.strip().isdigit():
            filtro |= Q(id_comunidad=int(q.strip()))
        comunidades = comunidades.filter(filtro)

    if tipo:
        comunidades = comunidades.filter(tipo_eleccion=tipo)

    if municipio:
        ids_m = Manzana.objects.filter(
            seccion__municipio_id=municipio
        ).values_list("id_comunidad", flat=True)
        ids_l = Localidad.objects.filter(
            seccion__municipio_id=municipio
        ).values_list("id_comunidad", flat=True)
        comunidades = comunidades.filter(
            id_comunidad__in=set(ids_m) | set(ids_l)
        )

    ids = list(comunidades.values_list("id_comunidad", flat=True))
    unidades = agregados_unidades(comunidad_ids=ids)

    por_comunidad = defaultdict(list)
    for fila in unidades.values():
        por_comunidad[fila["id_comunidad"]].append(fila)

    seccion_ids = {fila["seccion_id"] for fila in unidades.values()}
    secciones = {
        s.seccion: s
        for s in Seccion.objects.filter(pk__in=seccion_ids).only(
            "seccion", "municipio_id", "distrito_id"
        )
    }
    municipio_ids = {s.municipio_id for s in secciones.values()}
    municipios = dict(
        Municipio.objects.filter(municipio__in=municipio_ids).values_list(
            "municipio", "nombre"
        )
    )

    filas = []

    for comunidad in comunidades:
        unidades_comunidad = por_comunidad.get(comunidad.id_comunidad, [])
        sec_ids = {fila["seccion_id"] for fila in unidades_comunidad}
        municipios_comunidad = sorted(
            {
                municipios.get(secciones[sec_id].municipio_id, "")
                for sec_id in sec_ids
                if sec_id in secciones
            }
            - {""}
        )

        filas.append(
            {
                "id_comunidad": comunidad.id_comunidad,
                "nombre": comunidad.nombre,
                "tipo_eleccion": comunidad.tipo_eleccion,
                "tipo_display": TIPOS_ELECCION.get(
                    comunidad.tipo_eleccion, "Sin catálogo"
                ),
                "tipo_badge": TIPOS_BADGE.get(
                    comunidad.tipo_eleccion, "Sin catálogo"
                ),
                "municipios": municipios_comunidad,
                "secciones": len(sec_ids),
                "manzanas": sum(f["manzanas"] for f in unidades_comunidad),
                "localidades": sum(f["localidades"] for f in unidades_comunidad),
                "pe": sum(f["pe"] for f in unidades_comunidad),
                "ln": sum(f["ln"] for f in unidades_comunidad),
            }
        )

    campos = {
        "id_comunidad": "id_comunidad",
        "nombre": "nombre",
        "tipo_eleccion": "tipo_eleccion",
        "secciones": "secciones",
        "manzanas": "manzanas",
        "localidades": "localidades",
        "pe": "pe",
        "ln": "ln",
    }
    descendente = orden.startswith("-")
    campo = campos.get(orden.lstrip("-"), "id_comunidad")

    return sorted(
        filas,
        key=lambda fila: (
            fila[campo].lower()
            if isinstance(fila[campo], str)
            else fila[campo]
        ),
        reverse=descendente,
    )


def resumen_comunidad(comunidad_id):
    """Devuelve el expediente territorial agregado de una comunidad."""
    comunidad = Comunidad.objects.get(pk=comunidad_id)
    unidades = agregados_unidades(comunidad_ids=[comunidad_id])

    seccion_ids = {fila["seccion_id"] for fila in unidades.values()}
    secciones = {
        s.seccion: s
        for s in Seccion.objects.filter(pk__in=seccion_ids).select_related(
            "distrito", "municipio"
        )
    }
    resumenes = {
        fila["seccion"]["id"]: fila
        for fila in resumen_secciones(seccion_ids=seccion_ids)
    }

    catalogo = _catalogo_comunidades()
    unidades_seccion = agregados_unidades(seccion_ids=seccion_ids)
    por_seccion = defaultdict(list)
    for fila in unidades_seccion.values():
        por_seccion[fila["seccion_id"]].append(fila)

    filas = []

    for fila in sorted(
        unidades.values(),
        key=lambda f: (
            secciones[f["seccion_id"]].distrito_id,
            secciones[f["seccion_id"]].municipio_id,
            f["seccion_id"],
        ),
    ):
        seccion = secciones[fila["seccion_id"]]
        resumen = resumenes[fila["seccion_id"]]
        otras = [
            _info_comunidad(item["id_comunidad"], catalogo)
            for item in por_seccion[fila["seccion_id"]]
            if item["id_comunidad"] != comunidad_id
        ]
        otras.sort(key=lambda item: (item["tipo_eleccion"] or 9, item["nombre"]))

        filas.append(
            {
                "seccion": _info_seccion(seccion),
                "manzanas": fila["manzanas"],
                "localidades": fila["localidades"],
                "pe": fila["pe"],
                "ln": fila["ln"],
                "otras_comunidades": otras,
                "requiere_diferenciados": resumen["requiere_diferenciados"],
                "residual_pe": resumen["residual_pe"],
                "residual_ln": resumen["residual_ln"],
                "fecha_corte": resumen["fecha_corte"],
            }
        )

    return {
        "comunidad": {
            "id_comunidad": comunidad.id_comunidad,
            "nombre": comunidad.nombre,
            "tipo_eleccion": comunidad.tipo_eleccion,
            "tipo_display": TIPOS_ELECCION.get(
                comunidad.tipo_eleccion, "Sin catálogo"
            ),
            "tipo_badge": TIPOS_BADGE.get(
                comunidad.tipo_eleccion, "Sin catálogo"
            ),
        },
        "secciones": filas,
        "totales": {
            "secciones": len({f["seccion_id"] for f in unidades.values()}),
            "manzanas": sum(f["manzanas"] for f in unidades.values()),
            "localidades": sum(f["localidades"] for f in unidades.values()),
            "pe": sum(f["pe"] for f in unidades.values()),
            "ln": sum(f["ln"] for f in unidades.values()),
        },
        "municipios": sorted(
            {
                secciones[f["seccion_id"]].municipio.nombre
                for f in unidades.values()
            }
        ),
        "distritos": sorted(
            {secciones[f["seccion_id"]].distrito_id for f in unidades.values()}
        ),
        "residual_pe": sum(f["residual_pe"] for f in filas),
        "residual_ln": sum(f["residual_ln"] for f in filas),
        "fecha_corte": next(
            (f["fecha_corte"] for f in filas if f["fecha_corte"]),
            None,
        ),
    }
