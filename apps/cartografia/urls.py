from django.urls import path
from django.views.generic import RedirectView

from apps.cartografia.views import (
    Administration,
    CreatePUSINEX,
    DistrictPUSINEXPackageDownload,
    DistritoDetail,
    DistritoPDFView,
    Index,
    MunicipioDetail,
    MunicipioPDFView,
    PUSINEXLastUpdate,
    GeneratePUSINEXPackages,
    PusinexDetail,
    SeccionDetail,
    SeccionPSIPDFView,
    SeccionPusinexPDFView,
    StatePUSINEXPackageDownload,
    VNM2026Cobertura,
    VNM2026Index,
    VNM2026ActualizacionPackageDownload,
    VNM2026CoberturaPackageDownload,
    VNM2026Actualizacion,
    VNM2026Cobertura,
    VNM2026Index,
)
from .zore_are_views import ZoreDetail, AreDetail, asignaciones_geojson, colindancias_geojson
from .zore_are_personal import supervisor_detail, cae_detail
from .distrito_local_views import DistritoLocalDetail
from .zore_are_carga import cargar_zore_are
from .comunidad_views import (
    ComunidadDetail,
    ComunidadIndex,
    ComunidadesListados,
    comunidad_datos,
    comunidad_seccion_datos,
    comunidad_vecinas,
)

app_name = "cartografia"

urlpatterns = [
    path("comunidades/", ComunidadIndex.as_view(), name="comunidades"),
    path(
        "comunidades/listados/",
        ComunidadesListados.as_view(),
        name="comunidades_listados",
    ),
    path(
        "comunidades/seccion/<int:pk>/datos/",
        comunidad_seccion_datos,
        name="comunidad_seccion_datos",
    ),
    path(
        "comunidades/<int:pk>/datos/",
        comunidad_datos,
        name="comunidad_datos",
    ),
    path(
        "comunidades/<int:pk>/vecinas/",
        comunidad_vecinas,
        name="comunidad_vecinas",
    ),
    path("comunidades/<int:pk>", ComunidadDetail.as_view(), name="comunidad"),
    path(
        "comunidades/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:comunidad",
            permanent=False,
            query_string=True,
        ),
    ),
    path("zore-are/datos/", asignaciones_geojson, name="zore_are_api"),
    path("zore-are/colindancias/", colindancias_geojson, name="zore_are_colindancias"),
    path("zore-are/cargar/<int:distrito>/", cargar_zore_are, name="zore_are_carga"),
    path("zore/<int:pk>", ZoreDetail.as_view(), name="zore"),
    path(
        "zore/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:zore",
            permanent=False,
            query_string=True,
        ),
    ),
    path("are/<int:pk>", AreDetail.as_view(), name="are"),
    path(
        "are/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:are",
            permanent=False,
            query_string=True,
        ),
    ),
    path("zore/<int:pk>/supervisor/", supervisor_detail, name="zore_supervisor"),
    path("are/<int:pk>/cae/", cae_detail, name="are_cae"),
    path("distrito-local/<int:pk>", DistritoLocalDetail.as_view(), name="distrito_local"),
    path(
        "distrito-local/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:distrito_local",
            permanent=False,
            query_string=True,
        ),
    ),
    path(
        "vnm2026/",
        VNM2026Index.as_view(),
        name="vnm2026",
    ),
    path(
        "vnm2026/cobertura/",
        VNM2026Cobertura.as_view(),
        name="vnm2026_cobertura",
    ),
    path(
        "vnm2026/actualizacion/",
        VNM2026Actualizacion.as_view(),
        name="vnm2026_actualizacion",
    ),
    path(
        "vnm2026/cobertura/distrito/<int:district>/descargar/",
        VNM2026CoberturaPackageDownload.as_view(),
        name="vnm2026_cobertura_package",
    ),
    path(
        "vnm2026/actualizacion/distrito/<int:district>/descargar/",
        VNM2026ActualizacionPackageDownload.as_view(),
        name="vnm2026_actualizacion_package",
    ),
    path("pusinex/<int:pk>", PusinexDetail.as_view(), name="pusinex"),
    path(
        "pusinex/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:pusinex",
            permanent=False,
            query_string=True,
        ),
    ),
    path(
        "seccion/<int:pk>/pdf/psi/",
        SeccionPSIPDFView.as_view(),
        name="seccion_pdf_psi",
    ),
    path(
        "seccion/<int:pk>/pdf/pusinex/",
        SeccionPusinexPDFView.as_view(),
        name="seccion_pdf_pusinex",
    ),
    path("seccion/<int:pk>", SeccionDetail.as_view(), name="seccion"),
    path(
        "seccion/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:seccion",
            permanent=False,
            query_string=True,
        ),
    ),
    path(
        "municipio/<int:pk>/pdf/",
        MunicipioPDFView.as_view(),
        name="municipio_pdf",
    ),
    path("municipio/<int:pk>", MunicipioDetail.as_view(), name="municipio"),
    path(
        "municipio/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:municipio",
            permanent=False,
            query_string=True,
        ),
    ),
    path(
        "distrito/<int:pk>/pdf/",
        DistritoPDFView.as_view(),
        name="distrito_pdf",
    ),
    path("distrito/<int:pk>", DistritoDetail.as_view(), name="distrito"),
    path(
        "distrito/<int:pk>/",
        RedirectView.as_view(
            pattern_name="cartografia:distrito",
            permanent=False,
            query_string=True,
        ),
    ),
    path("latest/", PUSINEXLastUpdate.as_view(), name="latest"),
    path("gestion/", Administration.as_view(), name="administration"),
    path("gestion/subir/", CreatePUSINEX.as_view(), name="create"),
    path(
        "gestion/generar-paquetes/",
        GeneratePUSINEXPackages.as_view(),
        name="generate_packages",
    ),
    path(
        "paquetes/estatal/",
        StatePUSINEXPackageDownload.as_view(),
        name="state_package",
    ),
    path(
        "paquetes/distrito/<int:pk>/",
        DistrictPUSINEXPackageDownload.as_view(),
        name="district_package",
    ),
    path(
        "bgd/",
        RedirectView.as_view(
            pattern_name="cartografia:administration",
            permanent=False,
        ),
        name="bgd",
    ),
    path(
        "creation/",
        RedirectView.as_view(
            pattern_name="cartografia:create",
            permanent=False,
        ),
        name="creation_legacy",
    ),
    path(
        "paquete/",
        RedirectView.as_view(
            pattern_name="cartografia:state_package",
            permanent=False,
        ),
        name="paquete",
    ),
    path(
        "gestion/nuevo/",
        RedirectView.as_view(
            pattern_name="cartografia:create",
            permanent=False,
        ),
        name="create_legacy",
    ),
    path(
        "gestion/descargar-paquete/",
        RedirectView.as_view(
            pattern_name="cartografia:state_package",
            permanent=False,
        ),
        name="package_legacy",
    ),
    path("", Index.as_view(), name="index"),
]
