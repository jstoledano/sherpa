# Contexto de traspaso — Proyecto `sherpa`

> **Propósito de este archivo:** permitir que una sesión nueva de Command Code, ya en Ubuntu/WSL, continúe el trabajo sin perder el análisis hecho en Windows. Lee este documento completo antes de tocar archivos.

---

## 1. Objetivo

Crear un proyecto Django nuevo llamado **`sherpa`** a partir de la app existente **`pusinex`** del proyecto `cerebro`, renombrando la aplicación a **`cartografia`**. El proyecto debe usar el tema actual de `cerebro` (plantillas base en `src/apps/templates/cerebro`) y quedar preparado para ejecutarse con Docker/Compose en Ubuntu/WSL, incluyendo estáticos y media.

Reglas explícitas del usuario:

- **No borrar ni modificar `pusinex` en `cerebro`.** Solo copiar.
- La app copiada dentro de `sherpa` debe llamarse **`cartografia`**.
- En Windows 11 no hay Docker: solo se preparan los archivos. La construcción y ejecución se hará en Ubuntu/WSL.
- El modelo de dominio **`Pusinex`**, las cadenas `PUSINEX` y los nombres de producto **se conservan**; lo que se renombra es la app (paquete, namespace, carpetas de plantillas/estáticos, permisos y etiqueta de migraciones).

---

## 2. Estado actual

- Se exploró `cerebro` y se identificaron todas las piezas necesarias.
- **Todavía no se copió `pusinex` a `sherpa`** (la ejecución del script se detuvo a petición del usuario).
- Existe un script preparado en Windows: `C:\Users\javier.sanchezt\Projects\_sherpa_setup.py`. No se ejecutó.
- Este archivo se creó en `sherpa/CONTEXT.md`; la carpeta `sherpa` puede estar vacía salvo por este documento.
- El proyecto `cerebro` permanece intacto.

---

## 3. Rutas de origen y destino

Origen (solo lectura):

```text
cerebro/
├── src/
│   ├── apps/
│   │   ├── pusinex/                 ← app a copiar
│   │   ├── templates/
│   │   │   └── cerebro/             ← tema actual
│   │   │       ├── base.html
│   │   │       └── partials/
│   │   └── static/                  ← CSS, JS e imágenes del tema
│   └── core/
│       ├── settings.py              ← referencia de configuración
│       ├── urls.py                  ← ya usa el prefijo /cartografia/ para pusinex
│       └── templatetags/
│           ├── sgc.py               ← tag `active`
│           └── navbar_tags.py       ← tag `navbar_identity`
└── requirements.txt
```

Destino recomendado:

```text
sherpa/
├── manage.py
├── core/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── views.py
│   ├── wsgi.py
│   └── templatetags/
│       ├── __init__.py
│       ├── sgc.py
│       └── navbar_tags.py
├── apps/
│   ├── __init__.py
│   ├── cartografia/                 ← copia renombrada de pusinex
│   ├── templates/
│   │   ├── cerebro/                 ← tema copiado
│   │   ├── index.html               ← portada nueva de sherpa
│   │   ├── login.html
│   │   └── logout.html
│   ├── static/
│   │   ├── css/ine2026.css
│   │   ├── css/navbar-profile.css
│   │   ├── js/navbar-profile.js
│   │   └── img/{logo2026,favicons,logo_ite_32.jpg,fondo_login.jpg}
│   └── media/
│       ├── .gitkeep
│       └── pusinex/{paquetes,vnm2026/cobertura,vnm2026/actualizacion}/.gitkeep
├── requirements.txt
├── Dockerfile
├── compose.yaml
├── .env.example
├── .dockerignore
├── .gitignore
└── entrypoint.sh
```

> Nota: `cerebro` usa `BASE_DIR = src/`, por eso allí las apps viven en `src/apps`. En `sherpa` se propone `BASE_DIR` en la raíz del proyecto y las apps en `apps/`. Ajusta `manage.py` y `core/settings.py` a esa estructura.

---

## 4. Reglas de renombrado aplicadas a la copia

Renombrar **solo** lo que corresponde a la app:

| Antes | Después |
|---|---|
| Carpeta `apps/pusinex/` | `apps/cartografia/` |
| `apps.pusinex` (imports) | `apps.cartografia` |
| `app_name = "pusinex"` | `app_name = "cartografia"` |
| `class PusinexConfig` | `class CartografiaConfig` |
| `name = 'apps.pusinex'` | `name = 'apps.cartografia'` |
| `templates/pusinex/` | `templates/cartografia/` |
| `'pusinex/...'` en `template_name` / `{% include %}` | `'cartografia/...'` |
| `static/pusinex/` | `static/cartografia/` |
| `{% url 'pusinex:...' %}`, `reverse("pusinex:...")`, `pattern_name="pusinex:..."` | `cartografia:...` |
| `pusinex.add_pusinex`, `pusinex.generate_pusinex_packages`, etc. | `cartografia.*` |
| Dependencias de migración `("pusinex", ...)` | `("cartografia", ...)` |
| `apps.get_model("pusinex", ...)` | `apps.get_model("cartografia", ...)` |

**No renombrar:**

- `class Pusinex(models.Model)`
- `PusinexDetail`, `PusinexSerializer`, `PusinexViewSet`, `PUSINEXForm`
- Cadenas `PUSINEX`, `pusinex_form.html`, `pusinex_by_year.html`, etc.
- La carpeta de media `MEDIA_ROOT/pusinex/...` (ver nota en la sección 7).
- El permiso `generate_pusinex_packages` (solo cambia el prefijo de app: `cartografia.generate_pusinex_packages`).

### Pitfall importante: `apps.py` vs `config.py`

En `cerebro`, `apps/pusinex/apps.py` define `PusinexConfig`, pero `apps/pusinex/config.py` define `CartoConfig` (con `name = 'apps.pusinex'`). `cerebro/src/core/settings.py` referencia `apps.pusinex.config.PusinexConfig`, que **no existe en `config.py`**. Verifica esto al copiar. En `sherpa` deja una sola configuración clara:

```python
# apps/cartografia/apps.py
from django.apps import AppConfig

class CartografiaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.cartografia"
```

Y en `INSTALLED_APPS` usa `"apps.cartografia.apps.CartografiaConfig"` (o simplemente `"apps.cartografia"`). Si conservas `config.py`, haz que reexporte `CartografiaConfig` o elimínalo.

---

## 5. Tema de `cerebro`

La plantilla base real es:

```text
src/apps/templates/cerebro/base.html
```

Incluye:

```django
{% include 'cerebro/partials/_navbar.html' %}
{% include 'cerebro/partials/_carrousel.html' %}
...
{% include 'cerebro/partials/_footer.html' %}
```

### 5.1 Archivos a copiar

```text
src/apps/templates/cerebro/base.html
src/apps/templates/cerebro/partials/_navbar.html
src/apps/templates/cerebro/partials/_navbar_identity.html
src/apps/templates/cerebro/partials/_navbar_logout.html
src/apps/templates/cerebro/partials/_menu.html
src/apps/templates/cerebro/partials/_footer.html
src/apps/templates/cerebro/partials/_carrousel.html
src/apps/templates/cerebro/partials/_back2cart.html
```

No copies `cerebro/index.html` (es la portada del CMI y apunta a `docs`, KPIs, etc.). Crea una portada propia para `sherpa`.

### 5.2 Dependencias del tema que hay que resolver

`_navbar.html` usa:

```django
{% load static navbar_tags %}
{% navbar_identity request.user as identity %}
```

`_menu.html` usa:

```django
{% load sgc %}
{% active request '^/...' as ... %}
```

Por tanto, copia/crea en `core/templatetags/`:

- `navbar_tags.py` con `navbar_identity`
- `sgc.py` con `active` (puedes copiar solo ese tag; el resto del archivo de cerebro depende de `core.models.Remesa` y otras apps)

### 5.3 Adaptaciones obligatorias de las partials

Las partials originales enlazan a apps que **no existirán** en `sherpa` (`docs`, `pas`, `ideas`, `cecyrd`, `agenda`, `art141`, `pmml`). Si se copian tal cual, Django lanzará `NoReverseMatch`. Hay que recortarlas:

- **`_navbar.html`**: eliminar el formulario de búsqueda que apunta a `{% url 'docs:buscador' %}`. Conservar marca, menú, identidad y login/logout.
- **`_menu.html`**: dejar solo:
  - Portada (`{% url 'index' %}`)
  - Cartografía (desplegable con `cartografia:index`, `cartografia:vnm2026_cobertura`, `cartografia:vnm2026_actualizacion`, `cartografia:administration`)
  - El bloque de sesión ya está en `_navbar.html`.
- **`_footer.html`**: dejar enlaces a Portada, Cartografía, INE y enlaces externos. Eliminar `docs`, `pas`, `ideas`, `cecyrd`, etc.
- **`_back2cart.html`**: cambiar `{% url 'pusinex:index' %}` por `{% url 'cartografia:index' %}`.
- **`_carrousel.html`**: se puede conservar tal cual (solo usa `{% static %}` y JavaScript propio).

### 5.4 Plantillas de `cartografia`

La app copiada tiene 25 plantillas. Las activas ya extienden `cerebro/base.html`. Algunas plantillas antiguas o “copia” extienden `base.html` (legacy). Para que `sherpa` use un solo tema:

```django
{% extends 'base.html' %}      → {% extends 'cerebro/base.html' %}
{% extends "base.html" %}      → {% extends "cerebro/base.html" %}
```

También existen `templates/partials/_header.html` y `_styles.html` dentro de la app; consérvalos por si alguna plantilla antigua los incluye.

Plantillas activas relevantes y sus vistas:

| Vista | Plantilla |
|---|---|
| `Index` | `cartografia/index.html` |
| `SeccionDetail` | `cartografia/seccion_detail.html` |
| `DistritoDetail` | `cartografia/distrito_detail.html` |
| `MunicipioDetail` | `cartografia/municipio_detail.html` |
| `DistritoLocalDetail` | `cartografia/distrito_local_detail.html` |
| `CreatePUSINEX` | `cartografia/pusinex_form.html` |
| `Administration` | `cartografia/administration.html` |
| `VNM2026Index` | `cartografia/vnm2026_index.html` |
| `VNM2026Cobertura` / `Actualizacion` | `cartografia/vnm2026.html` |
| ZORE/ARE | `cartografia/zore_are_*.html` |
| `PUSINEXLastUpdate` | `cartografia/pusinex_last_update.html` (extiende `base.html` legacy) |

### 5.5 Estáticos del tema

Copiar desde `cerebro/src/apps/static/`:

```text
css/ine2026.css
css/navbar-profile.css
js/navbar-profile.js
img/logo2026/LOGO-COLOR-1.png
img/logo2026/boleta_ine_32.png
img/favicons/cropped-faviconI_NE_2026-*.png
img/logo_ite_32.jpg
img/fondo_login.jpg
```

La app copiada trae `static/pusinex/zore_are.js`; al renombrar la carpeta queda `static/cartografia/zore_are.js`. Verifica que las plantillas lo referencien como `{% static 'cartografia/zore_are.js' %}`.

Los mapas usan Leaflet desde CDN y `CARTO_BASEMAPS_API_KEY`. No hay assets locales de Leaflet.

---

## 6. Configuración Django recomendada (`core/settings.py`)

```python
BASE_DIR = Path(__file__).resolve().parent.parent
APPS_DIR = BASE_DIR / "apps"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.gis",
    "rest_framework",
    "django_filters",
    "crispy_forms",
    "crispy_bootstrap5",
    "apps.cartografia.apps.CartografiaConfig",
]

TEMPLATES[0]["DIRS"] = [APPS_DIR / "templates"]
TEMPLATES[0]["APP_DIRS"] = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [APPS_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_ROOT = APPS_DIR / "media"
MEDIA_URL = "/media/"
```

Puntos clave:

- `django.contrib.gis` es obligatorio: los modelos usan `MultiPolygonField`, `PointField` y `serialize("geojson", ...)`.
- `rest_framework` y `django_filters` son necesarios para `viewsets.py` / `serializers.py` (aunque hoy no estén ruteados).
- `crispy_forms` solo lo usa una plantilla “copia” antigua; puedes incluirlo o eliminar esa plantilla.
- `DATABASES`: usar `django-environ` con `DATABASE_URL=postgis://usuario:password@db:5432/sherpa`.
  - En Docker/Ubuntu: PostGIS.
  - No uses SQLite para esta app si vas a probar geometrías; necesitas SpatiaLite o PostGIS.
- `LANGUAGE_CODE = "es-mx"`, `TIME_ZONE = "America/Mexico_City"`, `USE_TZ = True`.
- `LOGIN_REDIRECT_URL = "cartografia:index"`, `LOGIN_URL = "/login/"`, `LOGOUT_REDIRECT_URL = "index"`.
- `CARTO_BASEMAPS_API_KEY` desde entorno.
- `DEFAULT_AUTO_FIELD = "django.db.models.AutoField"` o `BigAutoField` (los modelos ya declaran sus PK; mantén coherencia con las migraciones).
- En Linux/Docker, GDAL/GEOS se encuentran del sistema. **No** copies el bloque de `cerebro` que exige `QGIS_BIN` en Windows. Si hace falta, permite `GDAL_LIBRARY_PATH` y `GEOS_LIBRARY_PATH` por entorno.
- Caché: `LocMemCache` es suficiente para empezar; no copies la configuración de Redis de `cerebro` salvo que lo agregues a Compose.

### URLs raíz (`core/urls.py`)

```python
urlpatterns = [
    path("", Index.as_view(), name="index"),
    path("login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("cartografia/", include("apps.cartografia.urls")),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

`cerebro` ya monta `pusinex` bajo `/cartografia/`, así que se conserva la URL pública.

---

## 7. Media y compatibilidad de datos

`cerebro/src/apps/media/` contiene solo carpetas vacías (`cecyrd`, `docs`, `pas`, `pusinex`), sin archivos. En `sherpa` se preparan:

```text
apps/media/.gitkeep
apps/media/pusinex/paquetes/.gitkeep
apps/media/pusinex/vnm2026/cobertura/.gitkeep
apps/media/pusinex/vnm2026/actualizacion/.gitkeep
```

`views.py` usa rutas fijas:

```python
PACKAGE_DIRECTORY = Path(settings.MEDIA_ROOT) / "pusinex" / "paquetes"
VNM2026_DIRECTORY = Path(settings.MEDIA_ROOT) / "pusinex" / "vnm2026"
```

y el `upload_to` del modelo usa `os.path.join("pusinex", "pusinex")`. **Recomendación:** conservar `pusinex` en las rutas de media para no alterar el comportamiento ya probado. Si se decide usar `cartografia`, hay que cambiarlo de forma consistente en `models.py` y `views.py`.

### ¿Reutilizar la base de datos de `cerebro`?

Al cambiar la etiqueta de la app a `cartografia`, Django creará tablas `cartografia_*` y un historial de migraciones nuevo. Si se quisiera apuntar a la BD existente de `cerebro` (tablas `pusinex_*`), habría que:

- mantener `app_label = "pusinex"` en cada modelo, o
- declarar `db_table = "pusinex_..."` en cada `Meta`, y
- ajustar las migraciones.

Para un proyecto nuevo se recomienda **base de datos nueva**. Documenta esta decisión antes de migrar.

### Migraciones

Al copiar `migrations/`, hay que renombrar las referencias internas a la app:

```text
("pusinex", "0001_initial")  →  ("cartografia", "0001_initial")
apps.get_model("pusinex", ...) → apps.get_model("cartografia", ...)
```

La carpeta contiene dos migraciones `0008_*` y una `0009_merge_*`; se conservan los nombres. Verifica que `python manage.py makemigrations --check` no detecte cambios después del renombrado.

---

## 8. Docker / Ubuntu-WSL

### 8.1 `Dockerfile` (web)

Base recomendada:

```dockerfile
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev libgdal-dev gdal-bin libgeos-dev libproj-dev binutils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY src/ .

RUN mkdir -p /app/staticfiles /app/media

EXPOSE 8000

CMD ["gunicorn", "core.wsgi:application", \
     "--name", "sherpa", "--workers", "3", \
     "--bind", "0.0.0.0:8000", \
     "--access-logfile", "-", "--error-logfile", "-"]
```

> Ajusta `COPY src/ .` según la estructura final. Si `manage.py` queda en la raíz de `sherpa`, usa `COPY . .` con un `.dockerignore` adecuado.

### 8.2 `requirements.txt`

Mínimo probable:

```text
Django>=5.0,<6.0
django-environ
psycopg2-binary
gunicorn
whitenoise
djangorestframework
django-filter
openpyxl
django-crispy-forms
crispy-bootstrap5
```

Agrega lo que exija `cerebro` y realmente use la app copiada. `WeasyPrint`, `redis`, `django-redis`, `guardian`, `simple_history`, `tinymce`, `watson` y `compressor` **no** son necesarios para `cartografia` salvo que se incorporen explícitamente.

### 8.3 `compose.yaml`

Servicios:

- `db`: `postgis/postgis:16-3.4` (o `postgis/postgis:16-3.4-alpine`), volumen `sherpa-pgdata`, healthcheck con `pg_isready`.
- `web`: build local, `env_file: .env.container`, `depends_on: db (service_healthy)`, volúmenes `sherpa-staticfiles:/app/staticfiles` y `sherpa-media:/app/media`, puerto `8000:8000`.
- Comando de arranque: migrar + `collectstatic` + `gunicorn` (o `entrypoint.sh`).
- Usa red bridge normal y hostname `db`; evita `network_mode: host`, que da problemas en Docker Desktop/WSL.

Variables para `.env.container`:

```env
DJANGO_SETTINGS_MODULE=core.settings
SECRET_KEY=cambia-esto
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
DATABASE_URL=postgis://sherpa:sherpa@db:5432/sherpa
CARTO_BASEMAPS_API_KEY=
```

### 8.4 `entrypoint.sh`

```sh
#!/bin/sh
set -e

python manage.py collectstatic --noinput

until python manage.py migrate --noinput; do
  echo "Base de datos no disponible; reintentando en 3s..."
  sleep 3
done

exec gunicorn core.wsgi:application \
  --name sherpa --workers 3 --bind 0.0.0.0:8000 \
  --access-logfile - --error-logfile -
```

Ejecutar como `sh /app/entrypoint.sh` para no depender del bit de ejecución al copiar desde Windows.

### 8.5 Comandos en Ubuntu/WSL

```bash
cd ~/sherpa            # o /mnt/c/Users/javier.sanchezt/Projects/sherpa
cp .env.example .env.container
# editar .env.container
docker compose up --build -d
docker compose exec web python manage.py createsuperuser
docker compose logs -f web
```

Si se trabaja desde `/mnt/c`, el rendimiento de Docker es peor; se recomienda copiar el proyecto dentro del filesystem de WSL (`~/sherpa`).

---

## 9. Checklist para la sesión nueva

1. [X] Confirmar que `cerebro` está disponible (solo lectura) y localizar `src/apps/pusinex`.
2. [X] Ejecutar la copia `pusinex` → `sherpa/apps/cartografia` y renombrar carpetas `templates/pusinex` y `static/pusinex`.
3. [ ] Aplicar las reglas de renombrado de la sección 4.
4. [ ] Corregir el `extends 'base.html'` legacy → `cerebro/base.html`.
5. [ ] Corregir `filters.py`: `from control.models import Seccion` → `from .models import Seccion` (o eliminar el archivo si no se usa).
6. [ ] Crear `manage.py`, `core/{settings,urls,wsgi,views}.py` y `core/templatetags/{sgc,navbar_tags}.py`.
7. [ ] Copiar el tema (`cerebro/base.html` + partials) y recortar `_navbar`, `_menu`, `_footer`, `_back2cart`.
8. [ ] Copiar estáticos del tema y crear la estructura de `media/`.
9. [ ] Crear `requirements.txt`, `Dockerfile`, `compose.yaml`, `entrypoint.sh`, `.env.example`, `.dockerignore`, `.gitignore`.
10. [ ] Ejecutar `python manage.py check` y `python manage.py makemigrations --check`.
11. [ ] Construir en Ubuntu: `docker compose up --build`; resolver errores de GDAL/PostGIS si aparecen.
12. [ ] Crear superusuario y probar `/`, `/login/`, `/cartografia/`, `/cartografia/vnm2026/cobertura/`, `/cartografia/gestion/`.

---

## 10. Apéndice: script de copia/renombrado para Ubuntu

Guárdalo como `~/sherpa/tools/setup_cartografia.py` (o ejecútalo desde la raíz de `sherpa`). Ajusta `PROJECTS` si `cerebro` no está en `~/Projects`.

```python
from pathlib import Path
import re
import shutil

PROJECTS = Path.home() / "Projects"
SRC = PROJECTS / "cerebro" / "src"
DST = PROJECTS / "sherpa"

SRC_APP = SRC / "apps" / "pusinex"
DST_APP = DST / "apps" / "cartografia"

if DST_APP.exists():
    shutil.rmtree(DST_APP)
DST_APP.parent.mkdir(parents=True, exist_ok=True)
shutil.copytree(
    SRC_APP,
    DST_APP,
    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
)

for base in ("templates", "static"):
    old = DST_APP / base / "pusinex"
    new = DST_APP / base / "cartografia"
    if old.exists():
        if new.exists():
            shutil.rmtree(new)
        old.rename(new)

TEXT_SUFFIXES = {".py", ".html", ".js", ".css", ".txt", ".json", ".md", ".yml", ".yaml"}


def rewrite(path: Path) -> bool:
    text = path.read_text(encoding="utf-8-sig")
    original = text

    text = re.sub(r"apps\.pusinex", "apps.cartografia", text)
    text = re.sub(r'(app_name\s*=\s*)(["\'])pusinex\2', r"\1\2cartografia\2", text)
    text = re.sub(r"class\s+PusinexConfig\b", "class CartografiaConfig", text)
    text = re.sub(r'(["\'])pusinex/', r"\1cartografia/", text)
    text = re.sub(r"pusinex:", "cartografia:", text)
    text = re.sub(
        r"pusinex\.(add_pusinex|change_pusinex|delete_pusinex|view_pusinex|generate_pusinex_packages)",
        r"cartografia.\1",
        text,
    )

    if path.parent.name == "migrations":
        text = re.sub(r"([\(\[]\s*)([\"'])pusinex\2(\s*,)", r"\1\2cartografia\2\3", text)
        text = re.sub(r"(get_model\(\s*)([\"'])pusinex\2", r"\1\2cartografia\2", text)

    if path.suffix.lower() == ".html":
        text = text.replace("{% extends 'base.html' %}", "{% extends 'cerebro/base.html' %}")
        text = text.replace('{% extends "base.html" %}', '{% extends "cerebro/base.html" %}')

    if path.name == "filters.py":
        text = text.replace("from control.models import", "from .models import")

    if text != original:
        path.write_text(text, encoding="utf-8")
        return True
    return False


changed = 0
for path in DST_APP.rglob("*"):
    if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
        changed += int(rewrite(path))

# Tema
src_theme = SRC / "apps" / "templates" / "cerebro"
dst_theme = DST / "apps" / "templates" / "cerebro"
(dst_theme / "partials").mkdir(parents=True, exist_ok=True)
shutil.copy2(src_theme / "base.html", dst_theme / "base.html")
for item in (src_theme / "partials").iterdir():
    if item.is_file():
        shutil.copy2(item, dst_theme / "partials" / item.name)

# Estáticos
src_static = SRC / "apps" / "static"
dst_static = DST / "apps" / "static"
for folder in ("css", "js", "img/logo2026", "img/favicons"):
    src_dir = src_static / folder
    if src_dir.is_dir():
        shutil.copytree(src_dir, dst_static / folder, dirs_exist_ok=True)
for name in ("img/logo_ite_32.jpg", "img/fondo_login.jpg"):
    src_file = src_static / name
    if src_file.is_file():
        dst_file = dst_static / name
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)

# Media
media = DST / "apps" / "media"
for rel in ("", "pusinex/paquetes", "pusinex/vnm2026/cobertura", "pusinex/vnm2026/actualizacion"):
    folder = media / rel
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".gitkeep").touch()

print(f"Archivos modificados: {changed}")

print("Ocurrencias restantes de 'pusinex' (revisar que sean solo del dominio):")
pattern = re.compile(r"pusinex", re.IGNORECASE)
for path in DST_APP.rglob("*"):
    if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
        continue
    for no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if pattern.search(line):
            print(f"{path.relative_to(DST)}:{no}: {line.strip()[:160]}")
```

---

## 11. Riesgos y trampas conocidas

- **`NoReverseMatch` por partials del tema**: `_menu.html` y `_footer.html` enlazan a apps inexistentes. Recortarlas es obligatorio.
- **AppConfig duplicado/incorrecto**: `apps.py` y `config.py` en `pusinex` no coinciden con `settings.py` de `cerebro`. Deja una sola configuración en `sherpa`.
- **GDAL/GEOS**: sin `libgdal-dev`/`gdal-bin`/`libgeos-dev`, `django.contrib.gis` falla al importar. En Windows, `cerebro` depende de QGIS; en Docker/Linux usa librerías del sistema.
- **PostGIS**: no uses SQLite para geometrías. El servicio `db` debe ser PostGIS.
- **Etiqueta de app y tablas**: la app `cartografia` crea tablas `cartografia_*`. Si se pretende reutilizar la BD de `cerebro`, hay que mapear `db_table`/`app_label`.
- **Migraciones**: renombrar dependencias `("pusinex", ...)` o `migrate` fallará.
- **Media**: las rutas `MEDIA_ROOT/pusinex/...` están fijas en `views.py` y `models.py`. Cambiarlas solo si se hace de forma consistente.
- **Plantillas legacy**: `pusinex_last_update.html`, `pusinex_by_year.html`, `seccion_list.html`, `productos.html`, `localidad_detail.html` y las “copia” extienden `base.html`. Se cambiaron a `cerebro/base.html`; algunas usan clases Bootstrap y pueden verse distintas.
- **`filters.py`**: importa `control.models`, app inexistente. No está ruteado, pero conviene corregirlo.
- **`zore_are_carga.py`**: importa `management.commands.importar_zores_ares` al cargar el módulo; hay que copiar toda la carpeta `management/commands`.
- **Estáticos**: `STATIC_URL = "/static/"` (con slash inicial). `cerebro` usa `"assets/"` relativo, lo que puede romper rutas en páginas anidadas.
- **Windows → Linux**: finales de línea y permisos. El `entrypoint.sh` se invoca con `sh` para evitar problemas de bit ejecutable.

---

## 12. Referencias rápidas del código original

- App: `cerebro/src/apps/pusinex/`
- Modelos: `models.py` (`Entidad`, `Distrito`, `DistritoLocal`, `Municipio`, `Seccion`, `Pusinex`, `Localidad`, `Manzana`, `PelnResidualSeccion`, `ActualizacionMGE`, `CambioMGE`) y `zore_models.py` (`Zore`, `Are`, `SeccionAre`).
- Vistas: `views.py`, `zore_are_views.py`, `zore_are_personal.py`, `distrito_local_views.py`, `zore_are_carga.py`.
- URLs: `urls.py` (`app_name = "pusinex"`).
- Formulario: `forms.py` (`PUSINEXForm`).
- API (no ruteada): `serializers.py`, `viewsets.py`, `filters.py`.
- MGE: `mge/` (lectura de shapefiles con GDAL).
- Comandos: `management/commands/` (`actualizar_mge`, `actualizar_pe_ln`, `generar_vnm2026`, `importar_zores_ares`).
- Tema: `cerebro/src/apps/templates/cerebro/base.html` y `partials/`.
- Ruta pública en `cerebro`: `/cartografia/` → `apps.pusinex.urls`.

---

**Siguiente paso:** en la sesión nueva, lee este archivo, verifica las rutas y ejecuta el script del apéndice. Después completa la configuración de `core/`, el tema recortado y los archivos de Docker.
