# Sherpa

Proyecto Django de cartografía electoral para el estado de Tlaxcala. La aplicación
principal es `apps.cartografia`, expuesta bajo el prefijo `/cartografia/`.

El proyecto usa GeoDjango (`django.contrib.gis`) con PostGIS, por lo que necesita
las librerías de sistema GDAL, GEOS y PROJ.

> **Estado actual, datos cargados, variables y pendientes:** consulta
> [CONTEXT.md](CONTEXT.md).
> La ejecución recomendada es con Docker Compose; las instrucciones de
> instalación local de abajo son de referencia histórica.

## Requisitos

- Python 3.12 o superior.
- PostgreSQL con la extensión PostGIS.
- GDAL, GEOS y PROJ instalados en el sistema.
- Las dependencias de Python de `requirements.txt`.

## Instalación de GDAL, GEOS y PROJ

GeoDjango carga estas librerías de forma dinámica. Sin ellas `manage.py` no
arranca, aunque las dependencias de Python estén instaladas.

### Ubuntu / Debian (incluye WSL)

```bash
sudo apt update
sudo apt install -y \
    gdal-bin \
    libgdal-dev \
    libgeos-dev \
    libproj-dev \
    libpq-dev
```

`gdal-bin` aporta herramientas de diagnóstico y `libgdal-dev` / `libgeos-dev`
los encabezados y librerías compartidas. En un despliegue que no vaya a compilar
paquetes nativos, las librerías de ejecución `libgdal38` y `libgeos-c1t64`
(el nombre cambia según la versión de Ubuntu) son suficientes.

Verifica la instalación:

```bash
gdalinfo --version
geos-config --version
ldconfig -p | grep -Ei 'gdal|geos'
```

Si Django no encuentra las librerías, define sus rutas explícitamente:

```bash
export GDAL_LIBRARY_PATH="$(ldconfig -p | awk '/libgdal\.so/{print $NF; exit}')"
export GEOS_LIBRARY_PATH="$(ldconfig -p | awk '/libgeos_c\.so/{print $NF; exit}')"
```

`core/settings.py` respeta las variables `GDAL_LIBRARY_PATH` y
`GEOS_LIBRARY_PATH` cuando están definidas.

### macOS

```bash
brew install gdal geos proj postgresql@16 postgis
```

Si es necesario, apunta Django a las librerías de Homebrew:

```bash
export GDAL_LIBRARY_PATH="$(brew --prefix gdal)/lib/libgdal.dylib"
export GEOS_LIBRARY_PATH="$(brew --prefix geos)/lib/libgeos_c.dylib"
```

### Windows

Instala GDAL/GEOS con [OSGeo4W](https://trac.osgeo.org/osgeo4w/) o con
conda-forge (`conda install -c conda-forge gdal geos proj`). Después define las
rutas a las DLL:

```powershell
$env:GDAL_LIBRARY_PATH = "C:\OSGeo4W\bin\gdal.dll"
$env:GEOS_LIBRARY_PATH = "C:\OSGeo4W\bin\geos_c.dll"
```

## Base de datos PostGIS

Instala PostgreSQL y PostGIS y crea la base de datos:

```bash
sudo apt install -y postgresql postgis
sudo -u postgres createuser --createdb sherpa
sudo -u postgres createdb -O sherpa sherpa
sudo -u postgres psql -d sherpa -c "CREATE EXTENSION IF NOT EXISTS postgis;"
```

## Puesta en marcha

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Define las variables de entorno necesarias (los valores mostrados son los
predeterminados de desarrollo):

```bash
export SECRET_KEY="cambia-esto-en-produccion"
export DEBUG="True"
export ALLOWED_HOSTS="localhost,127.0.0.1"
export POSTGRES_DB="sherpa"
export POSTGRES_USER="sherpa"
export POSTGRES_PASSWORD="sherpa"
export POSTGRES_HOST="localhost"
export POSTGRES_PORT="5432"
export CARTO_BASEMAPS_API_KEY=""
```

Comprueba la configuración, aplica migraciones y arranca el servidor:

```bash
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

La portada queda en <http://127.0.0.1:8000/> y la cartografía en
<http://127.0.0.1:8000/cartografia/>.

## Docker

La imagen instala GDAL, GEOS y PROJ desde Debian, por lo que no hace falta
instalarlos en el host. Solo se necesita Docker con Compose.

```bash
cp .env.example .env
docker compose build
docker compose up -d
docker compose exec web python manage.py check
docker compose exec web python manage.py createsuperuser
```

La aplicación queda disponible en <http://127.0.0.1:8000/>.

Para ejecutar un comando puntual sin levantar la base de datos:

```bash
docker compose run --rm --no-deps web python manage.py check
```

Si el usuario no pertenece al grupo `docker`, usa `sudo docker compose ...` o
añádelo con `sudo usermod -aG docker "$USER"` y vuelve a iniciar sesión.

## Estructura

```text
sherpa/
├── manage.py
├── core/                  # Configuración y URLs del proyecto
├── apps/
│   ├── cartografia/       # Aplicación principal
│   ├── templates/         # Plantillas base y portada
│   ├── static/            # CSS, JS e imágenes
│   └── media/             # Archivos subidos (PUSINEX y VNM 2026)
└── requirements.txt
```
