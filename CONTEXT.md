# Contexto de traspaso — sherpa

> **Última actualización:** 2026-12-11
>
> Este documento reemplaza el contexto anterior basado en `cerebro`. Describe el estado real de `sherpa`, cómo levantarlo en otro equipo, qué datos contiene, qué se cambió y qué queda pendiente.

---

## 1. Resumen

`sherpa` es un proyecto Django + PostGIS para la cartografía electoral de Tlaxcala. Sustituye a la app `pusinex` de `cerebro`; el paquete se llama `apps.cartografia`, pero se conservan nombres de dominio como `Pusinex`, `PUSINEX` y las rutas de media `pusinex/`.

- **URL objetivo de producción:** <https://sgc.tlax.net/>
- **Servidor local actual:** <http://172.21.104.52:8000/cartografia/> y <http://127.0.0.1:8000/cartografia/>
- **Contenedores:** `sherpa-db-1` (PostGIS 16-3.4) y `sherpa-web-1` (Gunicorn en `0.0.0.0:8000`).
- **Repositorio:** rama `master`; el último commit es `b62ca50 Adaptación de modelos para comunidades`.
- **Importante:** hay cambios sin commit. Antes de moverte a otro equipo haz commit y push, o copia el árbol de trabajo completo.

---

## 2. Estado verificado

### Django

- `python manage.py check` → **System check identified no issues (0 silenced).**
- Migraciones de `cartografia`: `0001` a `0016` aplicadas.
- Migración `acceso.0001_initial` aplicada (`MagicLinkRequest`, `MagicLinkToken`).
- `python manage.py test` → **59 pruebas OK** (acceso, comunidades, límite de localidad).
- `django-anymail` 15.3 instalado en la imagen.
- `core` está en `INSTALLED_APPS` para registrar `core/templatetags/{sgc,navbar_tags}.py`.
- Acceso al CMI por enlace de correo (`apps.acceso`); `/admin/login/` conserva contraseña para administración.

### Base de datos

| Modelo | Registros |
|---|---:|
| `Comunidad` | 394 |
| `Localidad` | 878 |
| `Manzana` | 25,272 |
| `Seccion` | 636 |
| `Municipio` | 60 |
| `Distrito` | 3 |
| `DistritoLocal` | 15 |
| `Entidad` | 1 |
| `PelnResidualSeccion` (corte 2026-11-30) | 65 |

### Padrón Electoral y Lista Nominal

- Corte cargado: **2026-11-30**.
- `Entidad.pe = 1,098,608`; `Entidad.ln = 1,089,438`.
- Manzanas con `id_comunidad = 999`: 6,781; con comunidad real (1–399): 18,491.
- Localidades con `id_comunidad = 999`: 291; con comunidad real: 587.
- Residuales: 65 (62 manzanas no encontradas + 3 localidades no encontradas), 33 secciones afectadas.
- Los totales de entrada, manzanas, localidades y residuales cuadran exactamente con los agregados por sección, municipio, distrito, distrito local y entidad.

### Servidor

- Gunicorn escuchando en `0.0.0.0:8000`; imagen local reconstruida el 2026-12-14 con el acceso por correo.
- `/` redirige a `/login/` si no hay sesión; `/cartografia/` exige sesión y redirige a `/login/?next=...`.
- `/login/` solicita el enlace de correo; `/login/enlace/` muestra el botón sin consumir; `/admin/login/` conserva usuario y contraseña.
- Verificado en vivo: `/login/` 200, `/login/enlace/` 200, `/cartografia/` 302, `/` 302, `/media/pusinex/...` 302 sin sesión, GET a `/login/enlace/entrar/` 405.
- `/cartografia/` incluye una URL de CARTO con API key no vacía y Leaflet.
- El servidor actual se levantó con `ALLOWED_HOSTS=*` y con `POSTGRES_PASSWORD=sherpa` para usar el volumen local existente.
- En producción el router de Traefik debe permanecer desactivado hasta validar el piloto; ver `docs/PRODUCCION.md`.

---

## 3. Estructura

```text
sherpa/
├── manage.py
├── core/
│   ├── settings.py
│   ├── urls.py
│   ├── views.py
│   ├── wsgi.py
│   └── templatetags/{sgc,navbar_tags}.py
├── apps/
│   ├── __init__.py
│   ├── acceso/               # Enlace de acceso por correo, rate limit y canje
│   ├── cartografia/
│   │   ├── models.py
│   │   ├── urls.py
│   │   ├── views.py
│   │   ├── mge/                  # Importadores MGE
│   │   ├── management/commands/  # actualizar_mge, actualizar_pe_ln, ...
│   │   ├── migrations/           # 0001–0015
│   │   └── templates/cartografia/
│   ├── templates/
│   │   ├── cerebro/              # Tema activo
│   │   ├── index.html
│   │   ├── login.html
│   │   └── logout.html
│   ├── static/
│   └── media/
├── data/                         # Ignorado por git; datos de entrada
│   ├── 29/                       # BGD: ENTIDAD, DISTRITO_FEDERAL, ..., localidad/, manzana/
│   └── pe_lne/                   # XLSX de PE/LN y reporte
├── docs/
│   └── infra/docker-compose.yml  # Copia de referencia del compose compartido
├── AGENTS.md                     # Memoria del proyecto; importa el compose compartido
├── compose.yaml                  # Stack local de sherpa
├── Dockerfile
├── entrypoint.sh
├── requirements.txt
├── .env.example
├── .dockerignore
└── .gitignore
```

`data/` está ignorado por git. En otro equipo hay que copiarlo aparte o restaurar la base de datos.

---

## 4. Arranque en otro equipo

### 4.1 Requisitos

- Docker y Docker Compose.
- Acceso al socket de Docker (`sudo` o pertenecer al grupo `docker`).
- No hace falta Python, GDAL ni GEOS en el host: la imagen instala GDAL/GEOS/PROJ.
- La imagen base es `python:3.13-slim-trixie` porque Debian bookworm traía GDAL 3.6 y Django 6.1 emite el warning `gis.W001`; trixie trae GDAL ≥ 3.9.

### 4.2 Variables de entorno

El archivo real vive fuera del repositorio:

```text
/home/javier/.sherpa_env
```

En producción se usará la misma ruta. **No contiene secretos en el repositorio.**

Formato observado: mezcla líneas `VAR=valor` y `export VAR=valor`. Eso funciona al hacer `source`, pero **no necesariamente con `docker compose --env-file` ni con `systemd EnvironmentFile`**, que esperan `VAR=valor` sin `export`. Si producción usa systemd, conviene un archivo plano o un wrapper que haga `source`.

Variables presentes:

```text
ALLOWED_HOSTS
CARTO_BASEMAPS_API_KEY
CSRF_TRUSTED_ORIGINS
DEBUG
DEFAULT_FROM_EMAIL
MAILGUN_API_KEY
MAILGUN_SENDER_DOMAIN
MAILGUN_SMTP_HOST
MAILGUN_SMTP_PORT
MAILGUN_USER_NAME
MAILGUN_USER_PASS
POSTGRES_DB
POSTGRES_HOST
POSTGRES_PASSWORD
POSTGRES_PORT
POSTGRES_USER
SECRET_KEY
```

### 4.3 Arranque

En el host actual `sudo -E` no conserva el entorno, por eso se usa `sudo bash -c` y se carga el archivo dentro del shell de root:

```bash
sudo bash -c '
set -a
. /home/javier/.sherpa_env
set +a
cd /home/javier/Projects/sherpa
docker compose up -d db web
'
```

Para pruebas locales se usó además:

```bash
export POSTGRES_PASSWORD=sherpa
export ALLOWED_HOSTS="*"
```

La contraseña de PostgreSQL del `.sherpa_env` **no coincide** con la del volumen local actual, que se creó con `sherpa`. En producción habrá que alinear la contraseña o restaurar un volumen coherente.

Comandos básicos:

```bash
sudo docker compose build
sudo docker compose up -d db web
sudo docker compose ps
sudo docker compose logs -f web
sudo docker compose stop
```

### 4.4 Migraciones

```bash
sudo docker compose run --rm --no-deps web python manage.py migrate
sudo docker compose run --rm --no-deps web python manage.py check
```

### 4.5 Traspaso de datos

La opción más simple para conservar todo es mover la base de datos completa:

```bash
# En el equipo actual
sudo docker compose exec -T db pg_dump -U sherpa -d sherpa -Fc > sherpa.dump

# En el equipo nuevo, con el stack levantado
sudo docker compose exec -T db pg_restore -U sherpa -d sherpa --clean --if-exists < sherpa.dump
```

Si se parte de una base vacía, los datos se cargan con los comandos de la sección 6. Hay que copiar `data/29` y `data/pe_lne` al nuevo equipo, porque `data/` no está en git.

---

## 5. Variables de entorno

### Django

| Variable | Obligatoria | Uso |
|---|---|---|
| `SECRET_KEY` | Sí en producción | Firma de sesiones, CSRF y tokens |
| `DEBUG` | No (`True` por defecto) | Desarrollo/producción |
| `ALLOWED_HOSTS` | Sí en producción | Hosts/IPs/dominios permitidos |
| `CSRF_TRUSTED_ORIGINS` | Recomendada | Orígenes confiables para CSRF |
| `DJANGO_SETTINGS_MODULE` | No | `core.settings`; ya lo fijan `manage.py` y Compose |

### PostgreSQL

| Variable | Valor actual/local |
|---|---|
| `POSTGRES_DB` | `sherpa` |
| `POSTGRES_USER` | `sherpa` |
| `POSTGRES_PASSWORD` | Diferente entre `.sherpa_env` y el volumen local |
| `POSTGRES_HOST` | `db` |
| `POSTGRES_PORT` | `5432` |

### Mailgun

| Variable | Uso |
|---|---|
| `MAILGUN_API_KEY` | API key privada |
| `MAILGUN_SENDER_DOMAIN` | Dominio emisor (`tlax.net`) |
| `MAILGUN_API_URL` | Opcional; endpoint EU |
| `MAILGUN_WEBHOOK_SIGNING_KEY` | Opcional; webhooks |
| `DEFAULT_FROM_EMAIL` | Remitente visible |
| `SERVER_EMAIL` | Correos de error |
| `EMAIL_SUBJECT_PREFIX` | Prefijo de asuntos |
| `EMAIL_TIMEOUT` | Timeout |
| `MAILGUN_SMTP_HOST` | `smtp.mailgun.org` |
| `MAILGUN_SMTP_PORT` | `587` |
| `MAILGUN_USER_NAME` | Usuario SMTP |
| `MAILGUN_USER_PASS` | Contraseña SMTP |

### Cartografía

| Variable | Uso |
|---|---|
| `CARTO_BASEMAPS_API_KEY` | Basemaps de CARTO; se expone al navegador |

### Acceso por enlace de correo

| Variable | Valor por defecto | Uso |
|---|---|---|
| `MAGIC_LINK_TTL_MINUTES` | `15` | Vigencia del enlace |
| `MAGIC_LINK_WINDOW_MINUTES` | `15` | Ventana del rate limit |
| `MAGIC_LINK_MAX_PER_EMAIL` | `5` | Solicitudes por correo en la ventana |
| `MAGIC_LINK_MAX_PER_IP` | `20` | Solicitudes por IP en la ventana |
| `MAGIC_LINK_REQUIRED_PERMISSION` | `cartografia.view_seccion` | Permiso mínimo para recibir enlace |
| `SESSION_COOKIE_SECURE` | `not DEBUG` | Cookie de sesión solo HTTPS en producción |
| `CSRF_COOKIE_SECURE` | `not DEBUG` | Cookie CSRF solo HTTPS en producción |

### GeoDjango opcionales

| Variable | Uso |
|---|---|
| `GEOS_LIBRARY_PATH` | Ruta explícita a GEOS si no se encuentra |
| `GDAL_LIBRARY_PATH` | Ruta explícita a GDAL si no se encuentra |

En Docker normalmente no se necesitan.

---

## 6. Datos y modelos

### Modelos principales

- `Entidad`, `Distrito`, `DistritoLocal`, `Municipio`, `Seccion`.
- `Localidad`: incluye `id_comunidad` (`PositiveIntegerField`) con restricción 1–399/999.
- `Manzana`: incluye `id_comunidad` (`PositiveIntegerField`) con la misma restricción.
- `Comunidad`: catálogo.
  - `id_comunidad` (PK): 1–399 y 999.
  - `nombre`.
  - `tipo_eleccion`: choices:
    - `1` Voto Constitucional
    - `2` Usos y Costumbres
    - `3` Sin Comunidad
- `PelnResidualSeccion`, `ActualizacionMGE`, `CambioMGE`, `Zore`, `Are`, `SeccionAre`.

### Decisión sobre FK a `Comunidad`

`Localidad.id_comunidad` y `Manzana.id_comunidad` son enteros, **no ForeignKey**. Se decidió así por consistencia entre ambos modelos, porque el catálogo es estático y se administra aparte, y para no acoplar el orden de carga. La integridad se refuerza con:

- `CheckConstraint` de rango 1–399/999.
- Validación de existencia en `Comunidad` en el doctor y en el cargador de manzana.

Si se requiere integridad referencial estricta, se pueden promover ambos campos a FK en una migración futura.

### MGE (`apps.cartografia.mge`)

El pipeline ahora entiende el export plano:

```text
data/29/ENTIDAD.shp
data/29/DISTRITO_FEDERAL.shp
data/29/DISTRITO_LOCAL.shp
data/29/MUNICIPIO.shp
data/29/SECCION.shp
data/29/localidad/localidad.shp
data/29/manzana/manzana.shp
```

Alias soportados:

- `distrito_f` → `distrito`.
- `id_comunid` → `id_comunidad`.
- `fid` → `id` en localidad.

`revisar_manzana` y la carga de manzana se omiten si la capa no existe. La última actualización completa cargó **25,272 manzanas** con `id_comunidad` válido.

### Comandos de datos

```bash
# MGE
sudo docker compose run --rm --no-deps -v "$PWD/data:/app/data" \
  web python manage.py actualizar_mge /app/data

# PE/LN
sudo docker compose run --rm --no-deps -v "$PWD/data:/app/data" \
  web python manage.py actualizar_pe_ln /app/data/pe_lne
```

El directorio real de PE/LN es `data/pe_lne` (con “e”), no `data/pe_ln`.

### Catálogo `Comunidad`

El catálogo no tiene comando de actualización. Se cargó una sola vez desde:

```text
data/29/cat_comunidades.csv
```

Mapeo de `TIPO_ELECCION`:

```text
0 → 1 Voto Constitucional
1 → 2 Usos y Costumbres
3 → 3 Sin Comunidad
```

Se corrigieron seis nombres que venían con U+FFFD (`�`):

```text
22  BARRIO DE LA CONCEPCIÓN
58  PRIMERA SECCIÓN CUAXOMULCO (BARRIO DE ATENCO)
225 ACOPINALCO DEL PEÑÓN
316 SAN PEDRO MUÑOZTLA
331 SAN MIGUEL EL PIÑÓN
380 DIEGO MUÑOZ CAMARGO
```

Si se crea una base nueva, hay que volver a cargar el catálogo antes de manzanas. Se puede hacer con un script de una sola vez usando `Comunidad.objects.update_or_create` y el mapeo anterior. No se agregó management command porque el usuario indicó que el catálogo es estático y que los cambios futuros se harían por SQL.

### PE/LN

El comando espera:

- Directorio con archivos `.xlsx`.
- Nombre con `Corte_YYYY-MM-DD`.
- Hoja `Padron_lista_corte YYYY-MM-DD`.
- Encabezado exacto en las primeras 10 filas:
  `Entidad, Distrito, Municipio, Sección, Localidad, Manzana, Padrón, Lista_nominal`.
- Valores enteros no negativos.
- Un mismo corte para todos los archivos.

Es un **snapshot completo**: pone en cero todas las manzanas/localidades y restaura solo las filas presentes. En el corte 2026-11-30 hay 2,646 unidades de la BGD sin fila (2,289 manzanas y 357 localidades), que quedaron en cero. Hay que confirmar si el lote es completo.

Reporte generado:

```text
data/pe_lne/reporte_pe_ln_2026-11-30_20261211-134634.txt
```

---

## 7. Correo / Mailgun

La app usa **django-anymail con la API de Mailgun** por defecto:

```python
EMAIL_BACKEND = "anymail.backends.mailgun.EmailBackend"
ANYMAIL = {
    "MAILGUN_API_KEY": ...,
    "MAILGUN_SENDER_DOMAIN": ...,
}
```

Variables de remitente:

```text
DEFAULT_FROM_EMAIL=Equipo Técnico del SGC <sgc@tlax.net>
MAILGUN_SENDER_DOMAIN=tlax.net
```

Pruebas realizadas con éxito:

- API a `toledano@proton.me`, `javier.sanchezt@ine.mx`, `hugo.rivas@ine.mx`, `javier@toledano.org`, `jsanchez@vista.aero`, `toledano.mx@gmail.com`.
- SMTP a `javier.sanchezt@ine.mx` después de corregir el usuario SMTP a `sgc@tlax.net`.

### Importante: CA empresarial

El contenedor no confía por defecto en la CA de **Cloudflare Gateway** que usa la red. Los envíos API fallaron inicialmente con:

```text
SSLCertVerificationError: self-signed certificate in certificate chain
```

La prueba se hizo montando el bundle del host:

```text
-v /etc/ssl/certs/ca-certificates.crt:/tmp/host-ca.crt:ro
-e REQUESTS_CA_BUNDLE=/tmp/host-ca.crt
-e SSL_CERT_FILE=/tmp/host-ca.crt
```

Para producción hay que incorporar esa CA a la imagen (`update-ca-certificates`) o montar el bundle y definir `REQUESTS_CA_BUNDLE`/`SSL_CERT_FILE`. **El `sherpa-web` actual no tiene la CA**, así que un envío desde la app puede fallar aunque la API key sea correcta.

### SMTP

`core/settings.py` actualmente **no mapea** `MAILGUN_SMTP_HOST`, `MAILGUN_SMTP_PORT`, `MAILGUN_USER_NAME` ni `MAILGUN_USER_PASS`. El envío SMTP de prueba se hizo con un `EmailBackend` explícito en un script puntual. Si se quiere que la app use SMTP permanentemente, hay que:

1. Cambiar `EMAIL_BACKEND` a `django.core.mail.backends.smtp.EmailBackend`.
2. Mapear las variables `MAILGUN_SMTP_*` y `MAILGUN_USER_*` en `settings.py`.
3. Pasar esas variables en `compose.yaml`.
4. Usar `EMAIL_USE_TLS=True` para el puerto 587.

### Enlace de acceso por correo

- App `apps.acceso`; modelos `MagicLinkRequest` y `MagicLinkToken`.
- `/login/` solicita el enlace; `/login/enviado/` muestra el mensaje genérico.
- El enlace es `/login/enlace/#<token>`: el token va en el fragmento y no llega al servidor en el GET.
- `GET /login/enlace/` solo muestra el botón **Entrar al Cuadro de Mando**; no consume.
- `POST /login/enlace/entrar/` con CSRF canjea el token, lo marca usado y abre la sesión de Django.
- El token se guarda solo como SHA-256; el canje usa `select_for_update` dentro de una transacción para impedir dos usos simultáneos.
- Autorización: usuario activo, correo único entre usuarios activos y permiso `MAGIC_LINK_REQUIRED_PERMISSION` (`cartografia.view_seccion` por defecto). Se vuelve a comprobar al canjear.
- Rate limit por correo e IP con `MagicLinkRequest`; el mensaje de respuesta no revela si el correo existe.
- El correo desactiva el tracking de clics/aperturas de Mailgun para no reescribir el enlace.
- El middleware `CartografiaLoginRequiredMiddleware` exige sesión en `/cartografia/` y `/media/pusinex/`.
- PDFs de sección, distrito y municipio se sirven por vistas protegidas (`cartografia.view_seccion` / `cartografia.view_pusinex`); no se sirve `/media/` directamente.
- Las descargas PUSINEX exigen `cartografia.generate_pusinex_packages`; las VNM exigen `cartografia.view_seccion`.
- Comando de mantenimiento: `python manage.py limpiar_acceso --dias 7`.
- El piloto se hará con un buzón alternativo autorizado; la entrega a `ine.mx` está pendiente de confirmar.
- Detalle de despliegue, piloto, activación y reversión: `docs/PRODUCCION.md`.

---

## 8. Mapas / CARTO

- `CARTO_BASEMAPS_API_KEY` se lee de entorno y se pasa a las plantillas.
- La página `/cartografia/` ya incluye una URL de CARTO con key no vacía y Leaflet.
- La key es visible en el navegador; debe restringirse por dominio/referrer en CARTO.
- Si los tiles aparecen en blanco, revisar las restricciones de dominio de la key.

---

## 9. UI: navbar y footer

- El menú de la navbar solo deja activos los enlaces de Cartografía:
  - `/cartografia/`
  - `/cartografia/vnm2026/cobertura/`
  - `/cartografia/vnm2026/actualizacion/`
  - `/cartografia/gestion/`
- Se desactivaron Portada, Indicadores (CECyRD, Artículo 141), Documentación, Agenda e Ideas.
- El buscador de documentos (`docs:buscador`) quedó deshabilitado.
- En el footer se conservaron Portada, Cartografía y enlaces externos; se desactivaron Documentación, Planes de acción, Caja de ideas y CECyRD.
- Los partials legacy de `apps/cartografia/templates/partials/` están corregidos con URLs namespaced, pero no los incluye la plantilla activa.
- La navbar no renderizaba porque `core` no estaba en `INSTALLED_APPS`; ya está agregado.

---

## 10. Pendientes y advertencias

1. **Commit/push antes de cambiar de equipo.** Hay cambios sin commit; revisa `git status`. Esta entrega no hizo commit ni push.
2. **Agregar `sherpa` al compose compartido** (`docs/infra/docker-compose.yml` es solo una copia de referencia). El fragmento está en `docs/infra/sherpa.compose.fragment.yml`; no se ha modificado el Compose compartido. Mantener el router de Traefik desactivado hasta validar el piloto.
3. **Alinear la contraseña de PostgreSQL** del `.sherpa_env` con el volumen de producción. El volumen local usa `sherpa`.
4. **Crear un `sherpa.env` plano** desde `/home/javier/.sherpa_env` (`export` no es compatible con `env_file` de Compose).
5. **CA de Cloudflare Gateway** para que el contenedor pueda enviar por Mailgun API/SMTP.
6. **Piloto con buzón alternativo** (`javier@toledano.org` o `toledano.mx@gmail.com`). Confirmar después la entrega a `ine.mx`.
7. **Catálogo `Comunidad`**: su carga es manual. En una base nueva hay que recrearlo antes de cargar manzanas.
8. **Bootstrap de Distrito/DistritoLocal**: `actualizar_distrito` y `actualizar_distrito_local` requieren filas preexistentes. En una base nueva, `actualizar_mge` falla en el doctor de sección si no se siembran antes esos modelos. En este equipo se sembraron desde las capas; no hay management command para ello. Documentar/crear un bootstrap si se va a desplegar desde cero.
9. **Plantillas legacy** con URLs sin namespace (`create`, `municipio`, `vnm`, etc.) que no están activas, pero fallarían si se incluyen.
10. **`data/` no está en git**. Copiar `data/29` y `data/pe_lne` o restaurar el dump de la BD.
11. **Servidor local** ya reconstruido con el acceso por correo; si se modifican archivos, reconstruir/recargar (`docker compose up -d --build web`).
12. **Limpieza periódica** de solicitudes/tokens antiguos: programar `python manage.py limpiar_acceso`.
13. **Redirección de la intranet anterior** a `sgc.tlax.net`: fuera de esta entrega.

---

## 11. Changelog resumido

### 2026-12-10

- Conversión de `sherpa` a proyecto Django: `manage.py`, `core/`, `apps/__init__.py`, settings, URLs, WSGI y templatetags.
- Dependencias mínimas: Django, psycopg, DRF, django-filter, openpyxl; después gunicorn y whitenoise.
- Dockerización: `Dockerfile`, `compose.yaml`, `entrypoint.sh`, `.dockerignore`.
- `.gitignore`, `README.md`, `.env.example`.
- `manage.py check` OK.
- Se eliminó el virtualenv local y se pasó todo a Docker.

### 2026-12-14

- Acceso por enlace de correo (`apps.acceso`), modelos `MagicLinkRequest` y `MagicLinkToken`, migración `acceso.0001_initial`.
- Solicitud genérica, token hasheado, enlace con fragmento, confirmación GET sin consumo y canje POST atómico con CSRF.
- Rate limit por correo/IP y comando `limpiar_acceso`.
- Middleware de sesión obligatoria para `/cartografia/` y `/media/pusinex/`.
- PDFs de sección/distrito/municipio por vistas protegidas; se quitaron iframes de `/media/` y el servicio directo de media.
- Permisos en Administración, descargas PUSINEX y VNM 2026.
- 59 pruebas OK, incluyendo canje simultáneo, expiración, reuso, cuenta inactiva, CSRF, rate limit y accesos anónimos.
- Fragmento de Compose compartido en `docs/infra/sherpa.compose.fragment.yml` y guía en `docs/PRODUCCION.md`; router de Traefik desactivado hasta el piloto.
- El servidor local se reconstruyó y se verificó en vivo; los cambios están en la copia de desarrollo sin commit.

### 2026-12-11

- Se instalaron GDAL/GEOS en el host para pruebas y se cambió la imagen a Debian trixie para evitar `gis.W001`.
- Se cargaron las capas MGE y se adaptó el pipeline al export plano.
- Migraciones `0013` (Localidad.id_comunidad), `0014` (Comunidad) y `0015` (Manzana.id_comunidad).
- Catálogo `Comunidad` con 394 registros.
- Carga de 25,272 manzanas con `id_comunidad` validado.
- Carga de PE/LN corte 2026-11-30: 23,569 filas, 65 residuales, totales consistentes.
- Se desactivaron enlaces no cartográficos de navbar/footer.
- Se agregó `core` a `INSTALLED_APPS` para los templatetags.
- Mailgun/Anymail configurado; pruebas API y SMTP exitosas.
- Servidor levantado con la key de CARTO; `/cartografia/` incluye la key.
- Memoria del proyecto en `AGENTS.md` y copia del compose compartido en `docs/infra/docker-compose.yml`.

---

## 12. Archivos clave

- `core/settings.py` — configuración Django, DB, correo, CARTO, GeoDjango y acceso.
- `apps/acceso/` — solicitud de enlace, confirmación GET, canje POST, modelos y pruebas.
- `docs/infra/sherpa.compose.fragment.yml` — fragmento para el Compose compartido (router desactivado).
- `docs/PRODUCCION.md` — despliegue, piloto, activación, reversión y comprobaciones.
- `compose.yaml` — stack local.
- `Dockerfile` / `entrypoint.sh` — imagen y arranque.
- `.env.example` — plantilla de variables.
- `AGENTS.md` — memoria del proyecto; importa el compose compartido.
- `docs/infra/docker-compose.yml` — copia de referencia del compose de infraestructura.
- `apps/cartografia/models.py` — modelos, incluyendo `Comunidad`, `Localidad.id_comunidad`, `Manzana.id_comunidad`.
- `apps/cartografia/mge/` — importadores MGE.
- `apps/cartografia/management/commands/actualizar_mge.py` — pipeline MGE.
- `apps/cartografia/management/commands/actualizar_pe_ln.py` — pipeline PE/LN.
- `apps/templates/cerebro/` — tema activo.
- `apps/cartografia/templates/` — plantillas de cartografía.
- `data/29/` — BGD de entrada.
- `data/pe_lne/` — XLSX de PE/LN y reporte.
