from django.contrib.gis.geos import MultiPolygon, Polygon
from django.db import IntegrityError, transaction
from django.test import TestCase

from .limites import serializar_limites
from .models import Entidad, LimiteLocalidad, Municipio


def poligono(x=0, y=0):
    return MultiPolygon(
        Polygon(
            (
                (x, y),
                (x + 10, y),
                (x + 10, y + 10),
                (x, y + 10),
                (x, y),
            ),
            srid=32614,
        ),
        srid=32614,
    )


class LimiteLocalidadTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.entidad = Entidad.objects.create(
            entidad=29,
            nombre="TLAXCALA",
        )
        cls.municipio = Municipio.objects.create(
            entidad=cls.entidad,
            municipio=36,
            nombre="TLAXCALA",
        )

    def test_clave_y_texto(self):
        limite = LimiteLocalidad.objects.create(
            municipio=self.municipio,
            localidad=1,
            nombre="TOTOLAC",
            geom=poligono(),
        )

        self.assertEqual(limite.clave, "29.036.0001")
        self.assertEqual(str(limite), "29.036.0001 TOTOLAC")

    def test_unicidad_municipio_localidad(self):
        LimiteLocalidad.objects.create(
            municipio=self.municipio,
            localidad=1,
            nombre="TOTOLAC",
            geom=poligono(),
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LimiteLocalidad.objects.create(
                    municipio=self.municipio,
                    localidad=1,
                    nombre="DUPLICADO",
                    geom=poligono(20, 20),
                )

    def test_serializacion_incluye_clave(self):
        LimiteLocalidad.objects.create(
            municipio=self.municipio,
            localidad=1,
            nombre="TOTOLAC",
            geom=poligono(),
        )

        datos = serializar_limites(LimiteLocalidad.objects.all())

        self.assertEqual(len(datos["features"]), 1)
        self.assertEqual(
            datos["features"][0]["properties"]["clave"],
            "29.036.0001",
        )
