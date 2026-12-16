# Sherpa

Proyecto Django + GeoDjango para la cartografía electoral del estado de Tlaxcala.
La aplicación principal es `apps.cartografia`, expuesta bajo el prefijo
`/cartografia/`. Usa PostGIS para los datos geográficos, por lo que necesita las
librerías GDAL, GEOS y PROJ.

- **URL objetivo de producción:** <https://sgc.tlax.net/>
- **Despliegue actual:** Docker Compose (servicios `db` y `web`).
- **Estado de datos, pendientes y traspaso:** consulta [CONTEXT.md](CONTEXT.md).

## Estado actual

- Rama `master`; el proyecto tiene las migraciones `0001`–`0016` de
  `cartografia` y `0001` de `acceso`, que se aplican solas al arrancar el
  contenedor.
- `web` ejecuta Gunicorn en `0.0.0.0:8000`; `db` es PostGIS 16-3.4.
- `entrypoint.sh` corre `collectstatic`, aplica migraciones y arranca Gunicorn en
  cada `up`, así que no hay que lanzar esos pasos a mano.
- Los datos viven en el volumen `sherpa-pgdata`; la media en `sherpa-media`.
- El correo usa `django-anymail` con la **API de Mailgun**.
- El acceso al CMI en internet es por **enlace de correo** (`/login/`). El
  administrador conserva usuario y contraseña en `/admin/login/`.
- `/cartografia/`, sus endpoints de datos, PDFs y ZIP exigen sesión; los PDFs se
  sirven por vistas protegidas y `/media/` no se publica directamente.
- La cartografía usa los basemaps de CARTO con `CARTO_BASEMAPS_API_KEY`.
- `data/` está ignorado por git y **no forma parte de la imagen**; para cargar
  datos hay que montarlo (ver [Datos](#datos)).
- Despliegue, piloto, activación y reversión: [docs/PRODUCCION.md](docs/PRODUCCION.md).

Rutas principales:

```text
/                                        Portada (redirige a login sin sesión)
/login/                                  Solicitud de enlace por correo
/login/enlace/                           Confirmación del enlace (GET; botón POST)
/cartografia/                            Cartografía (requiere sesión)
/cartografia/vnm2026/                    VNM 2026
/cartografia/vnm2026/cobertura/          Cobertura
/cartografia/vnm2026/actualizacion/      Actualización
/cartografia/gestion/                    Gestión
/admin/login/                            Administración (contraseña)
/logout/                                 Cierre de sesión
```

## Requisitos

Para el camino recomendado (Docker) solo necesitas:

- Docker con el plugin Compose v2.
- Acceso al socket de Docker (`sudo` o pertenecer al grupo `docker`).
- El archivo `.env` con las variables (ver [Variables de entorno](#variables-de-entorno)).

La imagen `python:3.13-slim-trixie` instala GDAL, GEOS y PROJ, así que **no hace
falta instalar nada de eso en el host**. La instalación local sin Docker es
opcional y está al final.

## Variables de entorno

`core/settings.py` lee las variables directamente de `os.environ`; **Django no
lee archivos `.env` por sí mismo**. Quien las inyecta es Docker Compose.

### Dónde colocarlas

La forma recomendada es un archivo `.env` en la raíz del proyecto, junto a
`compose.yaml`:

```bash
cp .env.example .env
$EDITOR .env
```

Docker Compose lee automáticamente `./.env` desde el directorio donde ejecutas
`docker compose` y sustituye los valores `${VAR}` de `compose.yaml`. El archivo
está en `.gitignore` y en `.dockerignore`, así que nunca se versiona ni entra a la
imagen. Si ya existe el volumen `sherpa-pgdata`, `POSTGRES_PASSWORD` debe
coincidir con la contraseña con la que se inicializó ese volumen (el volumen
local actual usa `sherpa`); de lo contrario `web` no podrá conectar.

Formato del archivo:

- Una variable por línea con `VAR=valor`.
- **Sin `export`**, sin espacios alrededor del `=`.
- Los valores con espacios van entre comillas: `DEFAULT_FROM_EMAIL="Sherpa <postmaster@tlax.net>"`.
- Los comentarios con `#` sí se permiten.

Si prefieres mantener el archivo fuera del repositorio, pásalo con `--env-file`:

```bash
docker compose --env-file /ruta/externa/sherpa.env up -d
```

`--env-file` y `systemd` (`EnvironmentFile=`) esperan el mismo formato plano
`VAR=valor`; un archivo con `export` delante puede fallar. Si solo puedes usar
`source`, exporta el entorno antes de invocar Compose:

```bash
set -a
. /ruta/externa/sherpa.env
set +a
docker compose up -d
```

### Variables

**Django**

| Variable | Obligatoria en producción | Valor por defecto | Uso |
|---|---|---|---|
| `SECRET_KEY` | Sí | Clave insegura de desarrollo | Firma de sesiones, CSRF y tokens |
| `DEBUG` | Sí (`False`) | `True` | `False` en producción |
| `ALLOWED_HOSTS` | Sí | `localhost,127.0.0.1` | Lista separada por comas |
| `CSRF_TRUSTED_ORIGINS` | Sí | Vacío | Lista con esquema, p. ej. `https://sgc.tlax.net` |
| `DJANGO_SETTINGS_MODULE` | No | `core.settings` | Ya lo fijan `manage.py` y Compose |

**PostgreSQL / PostGIS**

| Variable | Valor por defecto | Uso |
|---|---|---|
| `POSTGRES_DB` | `sherpa` | Nombre de la base |
| `POSTGRES_USER` | `sherpa` | Usuario |
| `POSTGRES_PASSWORD` | `sherpa` | Contraseña; debe coincidir con el volumen |
| `POSTGRES_HOST` | `localhost` (`db` en Compose) | Host |
| `POSTGRES_PORT` | `5432` | Puerto |

**Correo (Mailgun vía django-anymail API)**

| Variable | Valor por defecto | Uso |
|---|---|---|
| `MAILGUN_API_KEY` | Vacío | API key privada; sin ella no se envían correos |
| `MAILGUN_SENDER_DOMAIN` | `tlax.net` | Dominio emisor |
| `MAILGUN_API_URL` | `https://api.mailgun.net/v3` en `.env.example` | Endpoint; EU usa `https://api.eu.mailgun.net/v3` |
| `MAILGUN_WEBHOOK_SIGNING_KEY` | Vacío | Opcional, webhooks |
| `EMAIL_BACKEND` | `anymail.backends.mailgun.EmailBackend` | Backend de correo |
| `DEFAULT_FROM_EMAIL` | `Sherpa <postmaster@tlax.net>` | Remitente visible |
| `SERVER_EMAIL` | `postmaster@tlax.net` | Correos de error |
| `EMAIL_SUBJECT_PREFIX` | `[Sherpa] ` | Prefijo de asuntos |
| `EMAIL_TIMEOUT` | `30` | Timeout en segundos |

`core/settings.py` **no** mapea variables SMTP (`MAILGUN_SMTP_*`,
`MAILGUN_USER_*`); el envío activo es por API. Para usar SMTP hay que cambiar
`EMAIL_BACKEND` y añadir el mapeo en `settings.py`.

**Acceso por enlace de correo**

| Variable | Valor por defecto | Uso |
|---|---|---|
| `MAGIC_LINK_TTL_MINUTES` | `15` | Vigencia del enlace |
| `MAGIC_LINK_WINDOW_MINUTES` | `15` | Ventana del rate limit |
| `MAGIC_LINK_MAX_PER_EMAIL` | `5` | Solicitudes por correo en la ventana |
| `MAGIC_LINK_MAX_PER_IP` | `20` | Solicitudes por IP en la ventana |
| `MAGIC_LINK_REQUIRED_PERMISSION` | `cartografia.view_seccion` | Permiso mínimo para recibir el enlace |
| `MAGIC_LINK_DAILY_GLOBAL_LIMIT` | `30` | Envíos aceptados o en vuelo por día |
| `MAGIC_LINK_DAILY_PER_EMAIL_LIMIT` | `4` | Envíos aceptados o en vuelo por correo y día |
| `MAGIC_LINK_EMAIL_COOLDOWN_SECONDS` | `120` | Espera mínima entre solicitudes del mismo correo |
| `SESSION_COOKIE_AGE` | `28800` | Vigencia máxima de la sesión desde el ingreso (8 horas) |
| `SESSION_COOKIE_SECURE` | `not DEBUG` | Cookie de sesión solo HTTPS en producción |
| `CSRF_COOKIE_SECURE` | `not DEBUG` | Cookie CSRF solo HTTPS en producción |

El permiso `cartografia.view_seccion` se asigna desde la administración de
Django. Si una cuenta no lo tiene, no recibe enlace aunque esté activa.

**Turnstile**

| Variable | Valor por defecto | Uso |
|---|---|---|
| `CLOUDFLARE_SITE_KEY` | Vacío | Clave pública del widget; obligatoria en producción |
| `CLOUDFLARE_SECRET_KEY` | Vacío | Secreto de Siteverify; no se registra ni se envía al navegador |

El login exige un desafío Turnstile en modo Managed. El servidor valida
Siteverify, el `hostname` de la petición y la antigüedad de `challenge_ts`
(300 s); además, el token solo puede usarse una vez. Si Cloudflare no responde
en 5 s, la configuración falta o la respuesta no es válida, no se envía nada a
Mailgun (fail closed).

Los límites diarios se calculan en `America/Mexico_City` y usan contadores
persistentes en `MagicLinkQuota`. La cuota se reserva antes de llamar a
Mailgun; si el proveedor falla, la reserva se libera y la solicitud queda como
`failed`. Los bloqueos se registran en `MagicLinkRequest` con `status=blocked`
y `blocked_reason`, sin revelar el motivo al cliente.

Para verificar el consumo, consulta `MagicLinkQuota` en el Admin de Django o:

```bash
docker compose exec sherpa python manage.py shell -c \
  "from django.utils import timezone; from apps.acceso.models import MagicLinkQuota; print(list(MagicLinkQuota.objects.filter(day=timezone.localdate()).values()))"
```

CSP autoriza `https://challenges.cloudflare.com` en `script-src`,
`connect-src` y `frame-src`, y conserva Google Maps (`maps.google.com` y
`www.google.com`), Leaflet, CARTO y las demás integraciones existentes.

**Cartografía**

| Variable | Valor por defecto | Uso |
|---|---|---|
| `CARTO_BASEMAPS_API_KEY` | Vacío | Basemaps; se expone al navegador, restringir por dominio en CARTO |

**GeoDjango (opcionales, solo instalación local)**

| Variable | Uso |
|---|---|
| `GDAL_LIBRARY_PATH` | Ruta explícita a GDAL si no se encuentra |
| `GEOS_LIBRARY_PATH` | Ruta explícita a GEOS si no se encuentra |

En Docker no se necesitan: la imagen las encuentra en el sistema.

## Puesta en marcha con Docker

```bash
cp .env.example .env     # y edita los valores reales
docker compose build
docker compose up -d
docker compose ps
```

En el primer `up`, `entrypoint.sh` espera a que `db` esté sana, aplica
migraciones y arranca Gunicorn. La aplicación queda en:

- <http://127.0.0.1:8000/>
- <http://127.0.0.1:8000/cartografia/>

Verifica y crea el superusuario:

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py createsuperuser
```

Comandos de operación:

```bash
docker compose logs -f web       # logs de la aplicación
docker compose stop              # detener sin borrar datos
docker compose down              # detener y borrar contenedores (conserva volúmenes)
docker compose down -v           # ¡borra también los volúmenes y los datos!
```

Si el usuario no pertenece al grupo `docker`, usa `sudo docker compose ...` o
añádelo con `sudo usermod -aG docker "$USER"` y vuelve a iniciar sesión.

## Datos

`data/` no está en git ni en la imagen (`.dockerignore` lo excluye). Hay dos
caminos para tener datos: restaurar un respaldo o cargarlos desde las fuentes.

### Restaurar un respaldo (recomendado para mover el proyecto)

```bash
# En el equipo de origen
docker compose exec -T db pg_dump -U sherpa -d sherpa -Fc > sherpa.dump

# En el equipo nuevo, con el stack levantado
docker compose exec -T db pg_restore -U sherpa -d sherpa --clean --if-exists < sherpa.dump
```

### Cargar desde las fuentes

Hay que copiar `data/29/` (BGD) y `data/pe_lne/` (XLSX de PE/LN) al proyecto.
Como no están en la imagen, se montan al ejecutar el comando:

```bash
# Capas MGE
docker compose run --rm -v "$PWD/data:/app/data" \
  web python manage.py actualizar_mge /app/data

# Padrón Electoral y Lista Nominal (snapshot completo del corte)
docker compose run --rm -v "$PWD/data:/app/data" \
  web python manage.py actualizar_pe_ln /app/data/pe_lne
```

Consideraciones:

- El catálogo `Comunidad` no tiene comando de actualización; se cargó una vez
  desde `data/29/cat_comunidades.csv` con `update_or_create`. En una base nueva
  hay que recrearlo **antes** de cargar manzanas.
- `actualizar_distrito` y `actualizar_distrito_local` requieren filas
  preexistentes. En una base vacía, `actualizar_mge` falla si antes no se
  siembran `Distrito` y `DistritoLocal`.
- El directorio de PE/LN es `data/pe_lne` (con “e”).
- Los detalles del corte cargado y sus residuales están en [CONTEXT.md](CONTEXT.md).

### Otros comandos

```bash
# Genera los ZIP distritales de Cobertura y Actualización VNM 2026 (van a media)
docker compose exec web python manage.py generar_vnm2026

# Carga CSV de ZORE/ARE (ejemplo, requiere montar el archivo; admite --simular)
docker compose run --rm -v "$PWD/data:/app/data" \
  web python manage.py importar_zores_ares /app/data/zore_are.csv
```

## Producción (`sgc.tlax.net`)

El `compose.yaml` de este repositorio es solo para el stack local y no publica
TLS. El fragmento listo para integrar en el Compose compartido está en
`docs/infra/sherpa.compose.fragment.yml`; **no se ha modificado**
`docs/infra/docker-compose.yml`.

El despliegue completo, el piloto con una cuenta de correo alternativa, la
activación del dominio y la reversión están en
[docs/PRODUCCION.md](docs/PRODUCCION.md). Puntos clave:

- Red `web-proxy` para Traefik y red privada `sherpa-internal` para `sherpa-db`.
- Traefik con `Host(\`sgc.tlax.net\`)`, entrypoint `websecure`,
  `tls=true`, `certresolver=letsencrypt` y puerto interno `8000`.
- Router específico `/admin` y `/admin/` con prioridad mayor y BasicAuth de
  Traefik mediante `usersFile` montado en solo lectura fuera del repositorio;
  Django Admin mantiene su login y permisos como segunda barrera.
- **Router desactivado** (`traefik.enable=false`) hasta terminar el piloto.
- El archivo de entorno de producción debe ser plano (`VAR=valor`); el
  `/home/javier/.sherpa_env` actual usa `export`.

Antes de exponerlo, ajusta al menos:

```dotenv
DEBUG=False
SECRET_KEY=<clave larga y aleatoria>
ALLOWED_HOSTS=sgc.tlax.net
CSRF_TRUSTED_ORIGINS=https://sgc.tlax.net
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
CLOUDFLARE_SITE_KEY=<site-key>
CLOUDFLARE_SECRET_KEY=<secret-key>
MAGIC_LINK_DAILY_GLOBAL_LIMIT=30
MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=4
MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=120
```

El Compose compartido ya reenvía todas las claves de `sherpa.env` al servicio
`sherpa`. Si `~/.sherpa_env` cambió, sincroniza antes de reconstruir:

```bash
sed 's/^export //' /home/javier/.sherpa_env > ./sherpa.env
chmod 600 ./sherpa.env
```

La reconstrucción de la imagen y la recreación del servicio las realiza el
responsable del despliegue; `entrypoint.sh` aplica `migrate` al arrancar. No
modifiques `docker-compose.yml` para estas variables.

Pendientes conocidos de producción:

- **Entrega a `ine.mx`:** no confirmada. El piloto se hace con un buzón
  alternativo autorizado (`javier@toledano.org` o `toledano.mx@gmail.com`).
- **CA empresarial:** el contenedor no confía en la CA de Cloudflare Gateway de
  la red, por lo que los envíos de Mailgun pueden fallar con
  `SSLCertVerificationError`. Hay que incorporar la CA a la imagen
  (`update-ca-certificates`) o montar el bundle y definir
  `REQUESTS_CA_BUNDLE`/`SSL_CERT_FILE`.
- **Contraseña de PostgreSQL:** alinear la del entorno con el volumen que se use.
- **Limpieza:** programar `python manage.py limpiar_acceso` periódicamente.

## Instalación local sin Docker (opcional)

Sirve para desarrollo o diagnóstico. Requiere Python 3.13 (o 3.12+),
PostgreSQL con PostGIS y las librerías GDAL, GEOS y PROJ.

### GDAL, GEOS y PROJ

GeoDjango carga estas librerías de forma dinámica; sin ellas `manage.py` no
arranca aunque las dependencias de Python estén instaladas.

**Ubuntu / Debian (incluye WSL)**

```bash
sudo apt update
sudo apt install -y gdal-bin libgdal-dev libgeos-dev libproj-dev libpq-dev
```

Verifica:

```bash
gdalinfo --version
geos-config --version
ldconfig -p | grep -Ei 'gdal|geos'
```

Si Django no las encuentra, exporta las rutas (`core/settings.py` las respeta):

```bash
export GDAL_LIBRARY_PATH="$(ldconfig -p | awk '/libgdal\.so/{print $NF; exit}')"
export GEOS_LIBRARY_PATH="$(ldconfig -p | awk '/libgeos_c\.so/{print $NF; exit}')"
```

**macOS**

```bash
brew install gdal geos proj postgresql@16 postgis
export GDAL_LIBRARY_PATH="$(brew --prefix gdal)/lib/libgdal.dylib"
export GEOS_LIBRARY_PATH="$(brew --prefix geos)/lib/libgeos_c.dylib"
```

**Windows:** instala con [OSGeo4W](https://trac.osgeo.org/osgeo4w/) o
conda-forge y define `GDAL_LIBRARY_PATH` / `GEOS_LIBRARY_PATH` apuntando a las
DLL.

### Base de datos

```bash
sudo apt install -y postgresql postgis
sudo -u postgres createuser --createdb sherpa
sudo -u postgres createdb -O sherpa sherpa
sudo -u postgres psql -d sherpa -c "CREATE EXTENSION IF NOT EXISTS postgis;"
```

### Entorno y arranque

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Sin Docker, las variables se exportan en la shell (Django no lee `.env`):

```bash
export SECRET_KEY="cambia-esto-en-produccion"
export DEBUG="True"
export ALLOWED_HOSTS="localhost,127.0.0.1"
export CSRF_TRUSTED_ORIGINS="http://localhost:8000,http://127.0.0.1:8000"
export POSTGRES_DB="sherpa"
export POSTGRES_USER="sherpa"
export POSTGRES_PASSWORD="sherpa"
export POSTGRES_HOST="localhost"
export POSTGRES_PORT="5432"
export CARTO_BASEMAPS_API_KEY=""
export MAILGUN_API_KEY=""
export MAILGUN_SENDER_DOMAIN="tlax.net"
```

Y luego:

```bash
python manage.py check
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Estructura

```text
sherpa/
├── manage.py
├── core/                  # Settings, URLs, WSGI, templatetags
├── apps/
│   ├── acceso/            # Acceso por enlace de correo
│   ├── cartografia/       # App principal: modelos, vistas, mge/, comandos
│   ├── templates/         # Tema activo (cerebro), portada, logout
│   ├── static/            # CSS, JS e imágenes
│   └── media/             # Archivos subidos (volumen sherpa-media)
├── data/                  # Ignorado por git; no existe si no se copia
├── docs/infra/            # Copia del compose compartido de infraestructura
├── compose.yaml           # Stack local (db + web)
├── Dockerfile
├── entrypoint.sh          # collectstatic + migrate + gunicorn
├── requirements.txt
├── .env.example           # Plantilla de variables
├── AGENTS.md              # Memoria del proyecto
└── CONTEXT.md             # Traspaso, datos y pendientes
```

## Solución de problemas

- **`web` no conecta con `db`:** revisa que `POSTGRES_PASSWORD` coincida con la
  del volumen existente y que `db` esté `healthy` (`docker compose ps`).
- **Tiles en blanco en el mapa:** la key de CARTO puede tener restricciones de
  dominio/referrer.
- **No se envían correos:** falta `MAILGUN_API_KEY`, el dominio emisor no está
  verificado o el contenedor no confía en la CA de la red.
- **`manage.py` falla al arrancar en local:** faltan GDAL/GEOS/PROJ o sus rutas.
- **Los cambios de código no aparecen:** la imagen se construye con el código
  dentro; usa `docker compose up -d --build` tras modificar archivos.
