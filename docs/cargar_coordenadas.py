#!/usr/bin/env python3
"""Carga las coordenadas fijas de las sedes del INE en Tlaxcala."""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from apps.cartografia.models import Distrito, Entidad

ENTIDAD_UBICA = {
    29: "19.3158125,-98.2363273",
}

DISTRITO_UBICA = {
    1: "19.4181839,-98.142527",
    2: "19.3227437,-98.2160082",
    3: "19.216635,-98.2379353",
}


def actualizar(modelo, valores):
    for clave, ubica in valores.items():
        objeto = modelo.objects.get(pk=clave)
        anterior = objeto.ubica

        if anterior == ubica:
            print(f"{modelo.__name__} {clave}: sin cambios ({ubica})")
            continue

        objeto.ubica = ubica
        objeto.save(update_fields=["ubica"])
        print(f"{modelo.__name__} {clave}: {anterior!r} -> {ubica!r}")


def main():
    actualizar(Entidad, ENTIDAD_UBICA)
    actualizar(Distrito, DISTRITO_UBICA)


if __name__ == "__main__":
    main()
