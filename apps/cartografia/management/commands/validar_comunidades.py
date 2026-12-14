from collections import Counter, defaultdict

from django.core.management.base import BaseCommand
from django.db.models import Count, Sum

from apps.cartografia.comunidades import (
    SIN_COMUNIDAD,
    TIPOS_ELECCION,
    agregados_unidades,
    resumen_comunidad,
    resumen_seccion,
    resumen_secciones,
)
from apps.cartografia.models import (
    Comunidad,
    Localidad,
    Manzana,
    PelnResidualSeccion,
)


class Command(BaseCommand):
    help = "Valida el catálogo y la clasificación de listados diferenciados."

    def handle(self, *args, **options):
        self._catalogo()
        self._unidades()
        self._clasificacion()
        self._casos()

    def _catalogo(self):
        self.stdout.write("")
        self.stdout.write(self.style.NOTICE("CATÁLOGO DE COMUNIDADES"))

        por_tipo = dict(
            Comunidad.objects.values("tipo_eleccion")
            .annotate(n=Count("id_comunidad"))
            .values_list("tipo_eleccion", "n")
        )
        for tipo, total in sorted(por_tipo.items()):
            self.stdout.write(
                f"  {tipo} {TIPOS_ELECCION.get(tipo, 'Desconocido')}: {total}"
            )

        self.stdout.write(
            f"  Reales (sin 999): {Comunidad.objects.exclude(id_comunidad=SIN_COMUNIDAD).count()}"
        )
        self.stdout.write(
            "  999: "
            f"{Comunidad.objects.filter(id_comunidad=SIN_COMUNIDAD).exists()}"
        )

    def _unidades(self):
        self.stdout.write("")
        self.stdout.write(self.style.NOTICE("UNIDADES TERRITORIALES"))
        self.stdout.write(f"  Manzanas: {Manzana.objects.count()}")
        self.stdout.write(f"  Localidades: {Localidad.objects.count()}")
        self.stdout.write(
            f"  Manzanas sin geometría: {Manzana.objects.filter(geom__isnull=True).count()}"
        )
        self.stdout.write(
            f"  Localidades sin geometría: {Localidad.objects.filter(geom__isnull=True).count()}"
        )

        unidades = agregados_unidades()
        self.stdout.write(f"  Pares (sección, comunidad): {len(unidades)}")

    def _clasificacion(self):
        self.stdout.write("")
        self.stdout.write(self.style.NOTICE("CLASIFICACIÓN POR SECCIÓN"))

        resumenes = resumen_secciones()
        distribucion = Counter(r["grupos"] for r in resumenes)
        self.stdout.write(
            "  Distribución de grupos: "
            + ", ".join(
                f"{grupos}->{total}"
                for grupos, total in sorted(distribucion.items())
            )
        )

        seleccion = [r for r in resumenes if r["requiere_diferenciados"]]
        self.stdout.write(
            f"  Secciones con 2-4 grupos y al menos una constitucional: {len(seleccion)}"
        )

        for r in seleccion:
            s = r["seccion"]
            self.stdout.write(
                f"    D{s['distrito']:02d} M{s['municipio']:03d} "
                f"S{s['id']:04d} | grupos={r['grupos']} "
                f"constitucionales={r['constitucionales_count']} "
                f"usos={r['usos_count']} 999={int(r['sin_comunidad'])} "
                f"LN={r['ln']} malReferenciadosLN={r['residual_ln']}"
            )

        sin_999 = self._seleccion_sin_999()
        self.stdout.write(
            f"  Variante excluyendo 999: {len(sin_999)} secciones"
        )
        diferencia = {r["seccion"]["id"] for r in seleccion} ^ set(sin_999)
        self.stdout.write(
            f"  Diferencia de secciones entre ambas variantes: {sorted(diferencia)}"
        )

        mas_de_cuatro = [
            r for r in resumenes
            if r["mas_de_cuatro"] and r["constitucionales_count"] >= 1
        ]
        self.stdout.write(
            f"  Secciones con más de 4 grupos y constitucional: {len(mas_de_cuatro)}"
        )
        for r in mas_de_cuatro:
            s = r["seccion"]
            self.stdout.write(
                f"    D{s['distrito']:02d} M{s['municipio']:03d} "
                f"S{s['id']:04d} | grupos={r['grupos']} "
                f"constitucionales={r['constitucionales_count']}"
            )

        self.stdout.write(
            "  Referencia histórica: 59 secciones. "
            f"Diferencia: {len(seleccion) - 59:+d}"
        )

    def _seleccion_sin_999(self):
        unidades = agregados_unidades()
        catalogo = {
            fila["id_comunidad"]: fila
            for fila in Comunidad.objects.values(
                "id_comunidad", "tipo_eleccion"
            )
        }
        por_seccion = defaultdict(set)

        for (seccion_id, id_comunidad) in unidades:
            if id_comunidad != SIN_COMUNIDAD:
                por_seccion[seccion_id].add(id_comunidad)

        seleccion = []

        for seccion_id, ids in por_seccion.items():
            if not 2 <= len(ids) <= 4:
                continue
            if not any(
                catalogo.get(id_comunidad, {}).get("tipo_eleccion") == 1
                for id_comunidad in ids
            ):
                continue
            seleccion.append(seccion_id)

        return sorted(seleccion)

    def _casos(self):
        for seccion_id in (192, 198):
            self._detalle_seccion(seccion_id)

        self.stdout.write("")
        self.stdout.write(self.style.NOTICE("SANTA MARÍA ACUITLAPILCO"))
        comunidades = Comunidad.objects.filter(
            nombre__icontains="ACUITLAPILCO"
        ).order_by("id_comunidad")

        if not comunidades:
            self.stdout.write("  No se encontró en el catálogo.")
            return

        for comunidad in comunidades:
            datos = resumen_comunidad(comunidad.id_comunidad)
            totales = datos["totales"]
            self.stdout.write(
                f"  {comunidad.id_comunidad:03d} {comunidad.nombre} "
                f"tipo={comunidad.tipo_eleccion} "
                f"secciones={totales['secciones']} "
                f"manzanas={totales['manzanas']} "
                f"localidades={totales['localidades']} "
                f"PE={totales['pe']} LN={totales['ln']}"
            )
            self.stdout.write(
                f"    Municipios: {', '.join(datos['municipios'])}"
            )
            self.stdout.write(
                f"    Distritos: {datos['distritos']}"
            )
            for fila in datos["secciones"]:
                s = fila["seccion"]
                otras = ", ".join(
                    f"{c['id_comunidad']}:{c['nombre']}"
                    for c in fila["otras_comunidades"]
                )
                self.stdout.write(
                    f"    D{s['distrito']:02d} M{s['municipio']:03d} "
                    f"S{s['id']:04d} | manzanas={fila['manzanas']} "
                    f"localidades={fila['localidades']} "
                    f"PE={fila['pe']} LN={fila['ln']} "
                    f"diferenciado={int(fila['requiere_diferenciados'])} "
                    f"otras=[{otras}]"
                )

    def _detalle_seccion(self, seccion_id):
        self.stdout.write("")
        self.stdout.write(
            self.style.NOTICE(f"SECCIÓN {seccion_id:04d}")
        )
        resumen = resumen_seccion(seccion_id)

        if resumen is None:
            self.stdout.write("  No existe.")
            return

        s = resumen["seccion"]
        self.stdout.write(
            f"  D{s['distrito']:02d} M{s['municipio']:03d} "
            f"PE={resumen['pe']} LN={resumen['ln']} "
            f"grupos={resumen['grupos']} "
            f"requiere={resumen['requiere_diferenciados']}"
        )

        for comunidad in resumen["comunidades"]:
            self.stdout.write(
                f"    {comunidad['id_comunidad']:03d} "
                f"{comunidad['nombre']} "
                f"tipo={comunidad['tipo_eleccion']} "
                f"manzanas={comunidad['manzanas']} "
                f"localidades={comunidad['localidades']} "
                f"PE={comunidad['pe']} LN={comunidad['ln']}"
            )

        filtro_residual = {"seccion_id": seccion_id}
        if resumen["fecha_corte"] is not None:
            filtro_residual["fecha_corte"] = resumen["fecha_corte"]

        residuales = PelnResidualSeccion.objects.filter(
            **filtro_residual
        ).aggregate(pe=Sum("padron"), ln=Sum("lista_nominal"))
        self.stdout.write(
            f"    mal referenciados PE={residuales['pe'] or 0} "
            f"LN={residuales['ln'] or 0}"
        )
        self.stdout.write(
            f"    conciliación PE={resumen['no_atribuible_pe']} "
            f"LN={resumen['no_atribuible_ln']}"
        )
