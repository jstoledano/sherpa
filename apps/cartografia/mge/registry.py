import re
from pathlib import Path


ENTIDAD_INE = 29


CAPAS = {
    "entidad": {
        "carpeta": "entidad",
        "archivo": "entidad.shp",
        "campos_obligatorios": {
            "entidad",
            "nombre",
        },
        "campos_opcionales": {
            "circunscri",
        },
    },

    "distrito": {
        "carpeta": "distrito",
        "archivo": "distrito.shp",
        "campos_obligatorios": {
            "entidad",
            "distrito",
            "tipo",
        },
        "campos_opcionales": set(),
    },

    "distrito_local": {
        "carpeta": "distrito_local",
        "archivo": "distrito_local.shp",
        "campos_obligatorios": {
            "entidad",
            "distrito_l",
        },
        "campos_opcionales": set(),
    },

    "municipio": {
        "carpeta": "municipio",
        "archivo": "municipio.shp",
        "campos_obligatorios": {
            "entidad",
            "municipio",
            "nombre",
        },
        "campos_opcionales": set(),
    },

    "seccion": {
        "archivo": "seccion.shp",
        "campos_obligatorios": {
            "entidad",
            "distrito",
            "distrito_l",
            "municipio",
            "seccion",
            "tipo",
        },
        "campos_opcionales": set(),
    },
    "localidad": {
        "carpeta": "localidad",
        "archivo": "localidad.shp",
        "campos_obligatorios": {
            "entidad",
            "distrito",
            "distrito_l",
            "municipio",
            "seccion",
            "localidad",
            "nombre",
            "tipo",
            "cabecera",
            "status",
            "control",
            "id",
            "id_comunidad",
        },
        "campos_opcionales": set(),
    },
    "manzana": {
        "carpeta": "manzana",
        "archivo": "manzana.shp",
        "campos_obligatorios": {
            "entidad",
            "distrito",
            "municipio",
            "seccion",
            "localidad",
            "manzana",
            "distrito_l",
            "id_comunidad",
        },
        "campos_opcionales": {
            "status",
            "control",
            "caso_captu",
            "disperso",
            "id",
            "tipo_manza",
        },
    },
    "limite_localidad": {
        "carpeta": "limite_localidad",
        "archivo": "limite_localidad.shp",
        "campos_obligatorios": {
            "municipio",
            "localidad",
            "nombre",
        },
        "campos_opcionales": {
            "id",
            "entidad",
            "tipo",
            "cabecera",
            "control",
        },
    },
}


CAMPOS_ALTERNATIVOS = {
    "distrito": {
        "distrito": ("distrito", "distrito_f"),
    },
    "seccion": {
        "distrito": ("distrito", "distrito_f"),
    },
    "localidad": {
        "id": ("id", "fid"),
        "id_comunidad": ("id_comunidad", "id_comunid"),
    },
    "manzana": {
        "id_comunidad": ("id_comunidad", "id_comunid"),
        "distrito": ("distrito", "distrito_f"),
    },
}


CANDIDATOS_PLANOS = {
    "entidad": ("ENTIDAD.shp",),
    "distrito": ("DISTRITO_FEDERAL.shp", "DISTRITO.shp"),
    "distrito_local": ("DISTRITO_LOCAL.shp",),
    "municipio": ("MUNICIPIO.shp",),
    "manzana": (
        "MANZANA.shp",
        "MANZANAS.shp",
        "manzana_comunidades.shp",
        "manzana/manzana_comunidades.shp",
    ),
    "limite_localidad": (
        "LIMITE_LOCALIDAD.shp",
        "limite_localidad.shp",
        "limite_localidad/LIMITE_LOCALIDAD.shp",
        "limite_localidad/limite_localidad.shp",
        "LIMITE_LOCALIDAD/LIMITE_LOCALIDAD.shp",
        "LIMITE_LOCALIDAD/limite_localidad.shp",
    ),
}


def resolver_campo(feature, campos, capa, nombre):
    for candidato in CAMPOS_ALTERNATIVOS.get(capa, {}).get(nombre, (nombre,)):
        if candidato in campos:
            return feature.get(candidato)
    return None


def _ruta_seccion(raiz_entidad):
    candidatos = []

    patron = re.compile(
        r"^seccion(?:_(\d+))?$"
    )

    for ruta in raiz_entidad.iterdir():
        if not ruta.is_dir():
            continue

        match = patron.match(ruta.name)

        if not match:
            continue

        shape = ruta / "seccion.shp"

        if shape.exists():
            numero = match.group(1)

            prioridad = (
                0
                if numero is None
                else int(numero)
            )

            candidatos.append(
                (prioridad, ruta)
            )

    if not candidatos:
        plano = raiz_entidad / "SECCION.shp"

        if plano.exists():
            return plano

        raise FileNotFoundError(
            "No se encontró un directorio de sección "
            "válido. Se esperaba 'seccion' o "
            "'seccion_<n>' con seccion.shp."
        )

    candidatos.sort(
        key=lambda item: item[0]
    )

    carpeta = candidatos[0][1]

    return carpeta / "seccion.shp"


def _ruta_localidad(raiz_entidad):
    candidatos = (
        raiz_entidad / "localidad" / "localidad.shp",
        raiz_entidad / "localidad_comunidades.shp",
        raiz_entidad / "localidad" / "localidad_comunidades.shp",
    )

    for candidato in candidatos:
        if candidato.exists():
            return candidato

    return candidatos[0]


def ruta_capa(raiz_bged, capa):
    raiz = Path(raiz_bged)

    raiz_entidad = (
        raiz
        / str(ENTIDAD_INE)
    )

    if capa == "seccion":
        return _ruta_seccion(
            raiz_entidad
        )

    if capa == "localidad":
        return _ruta_localidad(
            raiz_entidad
        )

    config = CAPAS[capa]

    ruta = (
        raiz_entidad
        / config["carpeta"]
        / config["archivo"]
    )

    if ruta.exists():
        return ruta

    for nombre in CANDIDATOS_PLANOS.get(capa, ()):
        candidato = raiz_entidad / nombre

        if candidato.exists():
            return candidato

    return ruta
