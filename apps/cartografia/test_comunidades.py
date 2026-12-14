import json
from datetime import date

from django.contrib.auth.models import Permission, User
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.test import TestCase
from django.urls import reverse

from .comunidades import (
    SIN_COMUNIDAD,
    catalogo_comunidades,
    resumen_comunidad,
    resumen_seccion,
    resumen_secciones,
)
from .models import (
    Comunidad,
    Distrito,
    DistritoLocal,
    Entidad,
    Localidad,
    Manzana,
    Municipio,
    PelnResidualSeccion,
    Seccion,
)

CORTE = date(2026, 11, 30)


def poligono(x, y):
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


class ComunidadesBaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.entidad = Entidad.objects.create(
            entidad=29, nombre="TLAXCALA", fecha_corte_pe_ln=CORTE
        )
        cls.distrito = Distrito.objects.create(
            entidad=cls.entidad, distrito=1, tipo=1, cabecera=""
        )
        cls.distrito_local = DistritoLocal.objects.create(
            entidad=cls.entidad, distrito_local=1, cabecera=""
        )
        cls.municipio = Municipio.objects.create(
            entidad=cls.entidad, municipio=1, nombre="TLAXCALA"
        )

        for cid, tipo in [
            (1, 1),
            (2, 1),
            (3, 2),
            (4, 1),
            (5, 1),
            (SIN_COMUNIDAD, 3),
        ]:
            Comunidad.objects.create(
                id_comunidad=cid,
                nombre=f"COMUNIDAD {cid}",
                tipo_eleccion=tipo,
            )

        cls.secciones = {}
        for numero in range(1, 14):
            cls.secciones[numero] = Seccion.objects.create(
                entidad=cls.entidad,
                distrito=cls.distrito,
                distrito_l=cls.distrito_local,
                municipio=cls.municipio,
                seccion=numero,
                tipo=1,
            )

        def manzana(seccion, comunidad, pe=10, ln=8, geom=True, num=1):
            return Manzana.objects.create(
                seccion=cls.secciones[seccion],
                localidad=1,
                manzana=num,
                id_comunidad=comunidad,
                padron=pe,
                lista_nominal=ln,
                geom=poligono(500000 + num * 20, 2100000) if geom else None,
            )

        def localidad(seccion, comunidad, pe=20, ln=15, num=1, id_bgd=None):
            return Localidad.objects.create(
                seccion=cls.secciones[seccion],
                localidad=num,
                nombre=f"LOCALIDAD {num}",
                tipo=1,
                cabecera=1,
                status=1,
                control=1,
                id_bgd=id_bgd or (seccion * 100 + num),
                id_comunidad=comunidad,
                padron=pe,
                lista_nominal=ln,
                geom=Point(500000 + num * 20, 2100100, srid=32614),
            )

        # 1: una sola comunidad constitucional
        manzana(1, 1)
        # 2: dos constitucionales
        manzana(2, 1, num=1)
        manzana(2, 2, num=2)
        # 3: constitucional + usos y costumbres
        manzana(3, 1, num=1)
        manzana(3, 3, num=2)
        # 4: constitucional + sin comunidad
        manzana(4, 1, num=1)
        manzana(4, SIN_COMUNIDAD, num=2)
        # 5: solo usos y costumbres
        manzana(5, 3)
        # 6: solo sin comunidad
        manzana(6, SIN_COMUNIDAD)
        # 7: misma comunidad en manzana y localidad
        manzana(7, 1)
        localidad(7, 1)
        # 8: tres grupos
        manzana(8, 1, num=1)
        manzana(8, 2, num=2)
        manzana(8, 3, num=3)
        # 9: cuatro grupos
        manzana(9, 1, num=1)
        manzana(9, 2, num=2)
        manzana(9, 3, num=3)
        manzana(9, 4, num=4)
        # 10: más de cuatro grupos
        for num, comunidad in enumerate([1, 2, 3, 4, 5], start=1):
            manzana(10, comunidad, num=num)
        # 11: residual de padrón y lista nominal
        manzana(11, 1, pe=30, ln=25)
        PelnResidualSeccion.objects.create(
            seccion=cls.secciones[11],
            fecha_corte=CORTE,
            localidad=1,
            manzana=10,
            padron=5,
            lista_nominal=4,
            edmslm="2901001010010000010",
            motivo="MANZANA_NO_ENCONTRADA",
        )
        # 12: geometría ausente
        manzana(12, 1, num=1)
        manzana(12, 1, num=2, geom=False)

        # 13: localidades de varias comunidades, incluida 999
        localidad(13, 1, pe=5, ln=4, num=1, id_bgd=1301)
        localidad(13, 3, pe=6, ln=5, num=2, id_bgd=1302)
        localidad(13, SIN_COMUNIDAD, pe=7, ln=6, num=3, id_bgd=1303)

        for seccion in cls.secciones.values():
            seccion.pe = (
                sum(seccion.manzanas.values_list("padron", flat=True))
                + sum(seccion.localidades.values_list("padron", flat=True))
                + sum(
                    seccion.peln_residuales.values_list("padron", flat=True)
                )
            )
            seccion.ln = (
                sum(seccion.manzanas.values_list("lista_nominal", flat=True))
                + sum(
                    seccion.localidades.values_list("lista_nominal", flat=True)
                )
                + sum(
                    seccion.peln_residuales.values_list(
                        "lista_nominal", flat=True
                    )
                )
            )
            seccion.save(update_fields=["pe", "ln"])

    def setUp(self):
        usuario = User.objects.create_user(
            username="tester",
            email="tester@example.com",
            password="tester",
        )
        usuario.user_permissions.add(
            Permission.objects.get(codename="view_seccion"),
            Permission.objects.get(codename="view_pusinex"),
        )
        self.client.force_login(usuario)


class ClasificacionTests(ComunidadesBaseTest):
    def test_una_comunidad_constitucional(self):
        resumen = resumen_seccion(1)
        self.assertEqual(resumen["grupos"], 1)
        self.assertFalse(resumen["requiere_diferenciados"])

    def test_dos_constitucionales(self):
        resumen = resumen_seccion(2)
        self.assertTrue(resumen["requiere_diferenciados"])
        self.assertTrue(resumen["constitucionales_multiples"])

    def test_constitucional_y_usos_costumbres(self):
        resumen = resumen_seccion(3)
        self.assertTrue(resumen["requiere_diferenciados"])
        self.assertEqual(resumen["usos_count"], 1)
        self.assertFalse(resumen["constitucionales_multiples"])

    def test_constitucional_y_sin_comunidad(self):
        resumen = resumen_seccion(4)
        self.assertTrue(resumen["requiere_diferenciados"])
        self.assertTrue(resumen["sin_comunidad"])
        self.assertEqual(resumen["grupos"], 2)

    def test_solo_usos_y_costumbres(self):
        resumen = resumen_seccion(5)
        self.assertFalse(resumen["requiere_diferenciados"])
        self.assertEqual(resumen["grupos"], 1)

    def test_solo_sin_comunidad(self):
        resumen = resumen_seccion(6)
        self.assertFalse(resumen["requiere_diferenciados"])
        self.assertTrue(resumen["sin_comunidad"])

    def test_deduplica_manzana_y_localidad(self):
        resumen = resumen_seccion(7)
        self.assertEqual(resumen["grupos"], 1)
        self.assertEqual(resumen["comunidades"][0]["manzanas"], 1)
        self.assertEqual(resumen["comunidades"][0]["localidades"], 1)

    def test_dos_tres_cuatro_grupos(self):
        self.assertEqual(resumen_seccion(2)["grupos"], 2)
        self.assertEqual(resumen_seccion(8)["grupos"], 3)
        self.assertEqual(resumen_seccion(9)["grupos"], 4)
        self.assertTrue(resumen_seccion(9)["requiere_diferenciados"])

    def test_mas_de_cuatro_grupos(self):
        resumen = resumen_seccion(10)
        self.assertEqual(resumen["grupos"], 5)
        self.assertTrue(resumen["mas_de_cuatro"])
        self.assertFalse(resumen["requiere_diferenciados"])

    def test_residual_no_se_reparte(self):
        resumen = resumen_seccion(11)
        self.assertEqual(resumen["residual_pe"], 5)
        self.assertEqual(resumen["residual_ln"], 4)
        self.assertEqual(resumen["pe_comunidades"], 30)
        self.assertEqual(resumen["pe_sin_comunidad"], 0)
        self.assertEqual(resumen["no_atribuible_pe"], 0)
        self.assertEqual(resumen["no_atribuible_ln"], 0)

    def test_resumen_global(self):
        resumenes = resumen_secciones()
        self.assertEqual(len(resumenes), 13)
        self.assertEqual(
            sum(1 for r in resumenes if r["requiere_diferenciados"]),
            6,
        )


class CatalogoTests(ComunidadesBaseTest):
    def test_excluye_999(self):
        ids = {fila["id_comunidad"] for fila in catalogo_comunidades()}
        self.assertNotIn(SIN_COMUNIDAD, ids)
        self.assertIn(1, ids)

    def test_agregados_por_comunidad(self):
        fila = next(
            fila for fila in catalogo_comunidades() if fila["id_comunidad"] == 1
        )
        self.assertGreaterEqual(fila["secciones"], 8)
        self.assertGreater(fila["manzanas"], 0)
        self.assertGreaterEqual(fila["localidades"], 1)

    def test_filtro_por_tipo(self):
        filas = catalogo_comunidades(tipo=2)
        self.assertEqual([f["id_comunidad"] for f in filas], [3])

    def test_busqueda_por_id(self):
        filas = catalogo_comunidades(q="2")
        self.assertEqual([f["id_comunidad"] for f in filas], [2])


class ExpedienteTests(ComunidadesBaseTest):
    def test_resumen_comunidad(self):
        datos = resumen_comunidad(1)
        self.assertEqual(datos["comunidad"]["id_comunidad"], 1)
        self.assertGreater(datos["totales"]["secciones"], 0)
        self.assertEqual(
            datos["totales"]["secciones"],
            len({f["seccion"]["id"] for f in datos["secciones"]}),
        )
        secciones = [f["seccion"]["id"] for f in datos["secciones"]]
        self.assertEqual(len(secciones), len(set(secciones)))


class VistasTests(ComunidadesBaseTest):
    def test_raiz_redirige_a_cartografia(self):
        respuesta = self.client.get("/")
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta.url, reverse("cartografia:index"))

    def test_logo_y_portada_apuntan_a_cartografia(self):
        respuesta = self.client.get(reverse("cartografia:index"))
        html = respuesta.content.decode()
        self.assertIn(
            'href="/cartografia/" class="btn btn-ghost h-auto min-h-0 px-2 py-2 cmi-brand"',
            html,
        )
        self.assertRegex(
            html,
            r'(?s)href="/cartografia/" class="flex items-center gap-2">.*?</svg>\s*Portada',
        )

    def test_menu_y_catalogo(self):
        respuesta = self.client.get(reverse("cartografia:index"))
        self.assertContains(respuesta, "/cartografia/comunidades/")

        respuesta = self.client.get(reverse("cartografia:comunidades"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Comunidades")
        self.assertContains(respuesta, "COMUNIDAD 1")
        self.assertNotContains(respuesta, ">Expediente</a>")
        self.assertRegex(
            respuesta.content.decode(),
            r'(?s)href="/cartografia/comunidades/1"[^>]*>.*?001.*?COMUNIDAD 1',
        )

    def test_badge_uyc(self):
        respuesta = self.client.get(reverse("cartografia:comunidades"))
        self.assertContains(
            respuesta,
            'badge badge-secondary badge-sm">UyC</span>',
        )

        respuesta = self.client.get(
            reverse("cartografia:seccion", args=[3])
        )
        self.assertContains(
            respuesta,
            'badge badge-secondary badge-sm">UyC</span>',
        )

    def test_listados(self):
        respuesta = self.client.get(reverse("cartografia:comunidades_listados"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "6 sección")

        respuesta = self.client.get(
            reverse("cartografia:comunidades_listados"),
            {"composicion": "multiples"},
        )
        self.assertContains(respuesta, "3 sección")

        respuesta = self.client.get(
            reverse("cartografia:comunidades_listados"),
            {"seccion": 2},
        )
        self.assertContains(respuesta, "1 sección")

    def test_listados_sin_paginacion(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidades_listados")
        )
        self.assertEqual(
            len(respuesta.context["filas"]),
            respuesta.context["total"],
        )
        self.assertNotContains(respuesta, "Página 1 de")

    def test_expediente_comunidad(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad", args=[1])
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "COMUNIDAD 1")

    def test_comunidad_999_inexistente(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad", args=[SIN_COMUNIDAD])
        )
        self.assertEqual(respuesta.status_code, 404)

    def test_seccion_conserva_expediente(self):
        respuesta = self.client.get(
            reverse("cartografia:seccion", args=[2]),
            {"comunidades": 1},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Comunidades")
        self.assertContains(respuesta, "Requiere listados diferenciados")
        self.assertContains(respuesta, 'id="map"')

    def test_localidades_agrupadas_por_comunidad(self):
        respuesta = self.client.get(
            reverse("cartografia:seccion", args=[13])
        )
        self.assertEqual(respuesta.status_code, 200)

        grupos = respuesta.context["grupos_localidades"]
        self.assertEqual(
            [g["comunidad"]["id_comunidad"] for g in grupos],
            [1, 3, SIN_COMUNIDAD],
        )
        self.assertEqual([g["total"] for g in grupos], [1, 1, 1])
        self.assertTrue(grupos[-1]["comunidad"]["es_sin_comunidad"])
        self.assertContains(respuesta, "999")

    def test_endpoint_seccion(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad_seccion_datos", args=[2])
        )
        self.assertEqual(respuesta.status_code, 200)
        datos = json.loads(respuesta.content)
        self.assertEqual(len(datos["manzanas"]["features"]), 2)
        self.assertIn("comunidades", datos["resumen"])
        self.assertEqual(datos["avisos"]["sin_geometria"], 0)

    def test_endpoint_comunidad(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad_datos", args=[1])
        )
        self.assertEqual(respuesta.status_code, 200)
        datos = json.loads(respuesta.content)
        self.assertGreater(len(datos["manzanas"]["features"]), 0)
        self.assertIn("secciones", datos)
        self.assertIn("totales", datos)

    def test_endpoint_vecinas(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad_vecinas", args=[1])
        )
        self.assertEqual(respuesta.status_code, 200)
        datos = json.loads(respuesta.content)
        self.assertIn("manzanas", datos)

    def test_endpoint_datos_999_inexistente(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad_datos", args=[SIN_COMUNIDAD])
        )
        self.assertEqual(respuesta.status_code, 404)

    def test_geometria_ausente(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad_seccion_datos", args=[12])
        )
        datos = json.loads(respuesta.content)
        self.assertEqual(datos["avisos"]["sin_geometria"], 1)
        self.assertEqual(len(datos["manzanas"]["features"]), 1)

    def test_geojson_en_wgs84(self):
        respuesta = self.client.get(
            reverse("cartografia:comunidad_seccion_datos", args=[2])
        )
        datos = json.loads(respuesta.content)
        coordenada = datos["manzanas"]["features"][0]["geometry"]["coordinates"][0][0][0]
        self.assertTrue(-180 <= coordenada[0] <= 180)
        self.assertTrue(-90 <= coordenada[1] <= 90)
