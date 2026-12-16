# Producción en `sgc.tlax.net`

Este documento cubre el despliegue de Sherpa en el Compose compartido de la
Red Toledana, el piloto del acceso por enlace de correo y la reversión.

## 1. Servicios y redes

El fragmento listo para integrar está en
`docs/infra/sherpa.compose.fragment.yml`. **No se ha modificado**
`docs/infra/docker-compose.yml`; hay que fusionar el fragmento con ese archivo.

- `sherpa`: Gunicorn en el puerto interno `8000`; se conecta a `web-proxy`
  (red externa de Traefik) y a `sherpa-internal` (red privada).
- `sherpa-db`: PostGIS 16-3.4; solo en `sherpa-internal`; sin puertos publicados.
- Volúmenes: `sherpa-pgdata`, `sherpa-staticfiles`, `sherpa-media`.
- El router de Traefik se entrega con `traefik.enable=false` y los labels finales
  comentados. **No se activa hasta validar el piloto.**

## 2. Archivo de entorno

El archivo `/home/javier/.sherpa_env` usa `export`. Docker Compose y systemd
esperan líneas `VAR=valor`. Crear un archivo plano junto al Compose compartido:

```bash
sed 's/^export //' /home/javier/.sherpa_env > ./sherpa.env
chmod 600 ./sherpa.env
```

Ajustar al menos:

```dotenv
DEBUG=False
SECRET_KEY=<clave larga y aleatoria>
ALLOWED_HOSTS=sgc.tlax.net
CSRF_TRUSTED_ORIGINS=https://sgc.tlax.net
POSTGRES_DB=sherpa
POSTGRES_USER=sherpa
POSTGRES_PASSWORD=<password>
POSTGRES_HOST=sherpa-db
POSTGRES_PORT=5432

MAILGUN_API_KEY=<key>
MAILGUN_SENDER_DOMAIN=tlax.net
DEFAULT_FROM_EMAIL=Equipo Técnico del SGC <sgc@tlax.net>
CARTO_BASEMAPS_API_KEY=<key>

MAGIC_LINK_TTL_MINUTES=15
MAGIC_LINK_WINDOW_MINUTES=15
MAGIC_LINK_MAX_PER_EMAIL=5
MAGIC_LINK_MAX_PER_IP=20
MAGIC_LINK_REQUIRED_PERMISSION=cartografia.view_seccion
MAGIC_LINK_DAILY_GLOBAL_LIMIT=30
MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=4
MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=120
CLOUDFLARE_SITE_KEY=<site-key>
CLOUDFLARE_SECRET_KEY=<secret-key>
SESSION_COOKIE_AGE=28800
```

El fragmento fija además `SESSION_COOKIE_AGE=28800` y
`MAGIC_LINK_TTL_MINUTES=15` en el bloque `environment` de `sherpa`, por encima
de lo que pueda contener `sherpa.env`: la sesión vence ocho horas después del
ingreso y el enlace quince minutos después de emitirse.

Las variables de Turnstile y de cuota diaria se leen de `sherpa.env`; no hace
falta modificar el `docker-compose.yml` compartido. El login valida el token
contra Siteverify, comprueba `hostname` y `challenge_ts` (300 s) y rechaza su
reutilización. Si Cloudflare no responde en 5 s o falta configuración, no se
envía correo (fail closed). Los límites diarios usan `MagicLinkQuota` y se
calculan en `America/Mexico_City`; los fallos de Mailgun liberan la reserva.

Las sesiones abiertas antes del despliegue conservan el `expire_date` que ya
tenían guardado en la base (hasta 12 horas con la configuración anterior); el
nuevo máximo rige para los ingresos posteriores. Si se requiere cortar de
inmediato las sesiones previas, ejecutar
`docker compose exec sherpa python manage.py clearsessions`.

Para el **piloto por HTTP** usar `SESSION_COOKIE_SECURE=False` y
`CSRF_COOKIE_SECURE=False` (ya es el valor del fragmento para el piloto). Al
activar HTTPS y el router, cambiar ambas a `True`.

`SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https")` ya está en
`core/settings.py`; no se configura en el env.

## 3. Despliegue

### 3.1 Respaldo previo en desarrollo

```bash
docker compose exec -T db pg_dump -U sherpa -d sherpa -Fc > sherpa.dump

docker run --rm -v sherpa_sherpa-media:/src -v "$PWD":/backup alpine \
  tar -czf /backup/sherpa-media.tgz -C /src .
```

Guardar una copia del Compose compartido antes de fusionar el fragmento.

### 3.2 Construcción

```bash
# En la carpeta del Compose compartido, con el repo clonado en ./sherpa
docker compose config
docker compose build sherpa
```

### 3.3 Base de datos y media

```bash
docker compose up -d sherpa-db

docker compose exec -T sherpa-db \
  pg_restore -U sherpa -d sherpa --clean --if-exists < sherpa.dump

docker run --rm -v <proyecto>_sherpa-media:/dest -v "$PWD":/backup alpine \
  tar -xzf /backup/sherpa-media.tgz -C /dest
```

Sustituir `<proyecto>` por el nombre del proyecto Compose de infraestructura
(por ejemplo, `infra`).

### 3.4 Arranque y migraciones

```bash
docker compose up -d sherpa
docker compose ps
docker compose logs --tail=100 sherpa
docker compose exec sherpa python manage.py check
docker compose exec sherpa python manage.py showmigrations
```

El entrypoint ejecuta `collectstatic`, `migrate` y Gunicorn. La migración nueva
es `acceso.0001_initial`.

### 3.5 Cuenta piloto

La base local actual **no tiene usuarios** (`User.objects.count() == 0`). Si se
restaura ese dump en producción, hay que crear primero el administrador y las
cuentas autorizadas:

```bash
docker compose exec sherpa python manage.py createsuperuser
```

Después, desde `/admin/`, crear o habilitar una cuenta activa con un correo
alternativo ya probado con Mailgun (`javier@toledano.org` o
`toledano.mx@gmail.com`). Asignar al menos:

- `cartografia.view_seccion` (permiso mínimo para solicitar y canjear el enlace).
- `cartografia.view_pusinex` si debe ver planos PUSINEX/administración.
- `cartografia.generate_pusinex_packages` si debe descargar paquetes PUSINEX.

El correo debe ser único entre usuarios activos. Si hay duplicados, Sherpa no
envía enlace.

### 3.6 Piloto con router desactivado

Publicar temporalmente un puerto local/LAN (por ejemplo `8010:8000` o
`127.0.0.1:8010:8000` con túnel SSH) y añadir ese host a `ALLOWED_HOSTS` y
`CSRF_TRUSTED_ORIGINS`.

Probar:

1. `http://<host>:8010/login/` muestra el formulario de correo.
2. Solicitar enlace para la cuenta piloto.
3. El correo llega al buzón real; el enlace tiene la forma
   `http://<host>:8010/login/enlace/#<token>`.
4. Abrir el enlace: la página muestra el botón **Entrar al Cuadro de Mando**;
   abrirla no consume el token.
5. Pulsar el botón: se canjea el enlace y se abre la sesión.
6. Volver a abrir o pulsar el enlace: se rechaza.
7. Cerrar sesión y probar que `/cartografia/`, datos, PDF y ZIP sin sesión
   redirigen a `/login/`.
8. Probar un enlace vencido y un usuario desactivado.
9. Revisar los logs: no debe aparecer el token; solo `/login/enlace/` y
   `/login/enlace/entrar/`.
10. Revisar Mailgun: eventos `accepted` y `delivered`.

No activar Traefik durante esta etapa.

### 3.7 Activación del dominio

- Fusionar/activar los labels de Traefik y quitar `traefik.enable=false`.
- Retirar el puerto temporal.
- Ajustar `ALLOWED_HOSTS=sgc.tlax.net`,
  `CSRF_TRUSTED_ORIGINS=https://sgc.tlax.net`, `SESSION_COOKIE_SECURE=True` y
  `CSRF_COOKIE_SECURE=True`.
- Verificar que `sgc.tlax.net` resuelve al servidor y que el certificado
  Let's Encrypt se emite.
- `docker compose up -d sherpa`.
- Probar `https://sgc.tlax.net/login/`, el flujo completo y `/cartografia/`.
- Solo entonces anunciar el acceso.

### 3.8 Protección de `/admin` con BasicAuth en Traefik

El fragmento define el router `sherpa-admin` con prioridad explícita `1000`
sobre el router general (`priority=100`), con la regla
`Host(\`sgc.tlax.net\`) && (Path(\`/admin\`) || PathPrefix(\`/admin/\`))`, y el
middleware `sherpa-admin-auth` con
`usersfile=/etc/traefik/auth/sherpa-admin.users`. Ese archivo debe vivir fuera
del repositorio y montarse en el contenedor de Traefik en modo solo lectura.
Django Admin conserva su autenticación y permisos como segunda barrera.

1. Crear el archivo de credenciales en el host, fuera de `sherpa`:

   ```bash
   sudo install -d -m 700 /srv/traefik/auth
   sudo htpasswd -cB /srv/traefik/auth/sherpa-admin.users sherpa-admin
   sudo chmod 640 /srv/traefik/auth/sherpa-admin.users
   ```

   Si `htpasswd` no está instalado en el host, se puede generar con la imagen
   de Apache (sustituir `CONTRASEÑA`):

   ```bash
   docker run --rm httpd:2.4-alpine \
     htpasswd -nbB sherpa-admin 'CONTRASEÑA' \
     | sudo tee /srv/traefik/auth/sherpa-admin.users >/dev/null
   sudo chmod 640 /srv/traefik/auth/sherpa-admin.users
   ```

2. Añadir el montaje de solo lectura al servicio `traefik` del Compose
   compartido (no al fragmento ni al repositorio `sherpa`):

   ```yaml
   volumes:
     - "/srv/traefik/auth:/etc/traefik/auth:ro"
   ```

3. Aplicar los cambios y recargar Traefik:

   ```bash
   docker compose config
   docker compose up -d traefik sherpa
   ```

4. Comprobar desde fuera:

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' https://sgc.tlax.net/admin
   curl -s -o /dev/null -w '%{http_code}\n' https://sgc.tlax.net/admin/
   curl -s -o /dev/null -w '%{http_code}\n' https://sgc.tlax.net/admin/login/
   ```

   Las tres deben responder `401` sin credenciales BasicAuth. Con `-u
   sherpa-admin`, `/admin/` debe mostrar o redirigir al login de Django. Una
   cuenta de Django sin `is_staff`/permisos no puede administrar Django aunque
   supere BasicAuth. `/login/` debe seguir en `200` y `/cartografia/` en `302`
   hacia `/login/`, sin pedir BasicAuth.

## 4. Reversión

1. **Ocultar sin borrar datos**
   - Poner `traefik.enable=false` o comentar los labels del router.
   - `docker compose up -d sherpa` para que Traefik retire el router.
   - Retirar el puerto temporal si se publicó.

2. **Detener servicios**
   ```bash
   docker compose stop sherpa
   docker compose rm -f sherpa
   docker compose stop sherpa-db
   ```
   **No usar `docker compose down -v`**: borraría los volúmenes.

3. **Restaurar datos si una migración o carga falla**
   - Detener `sherpa`.
   - Restaurar el dump previo en `sherpa-db`:
     ```bash
     docker compose exec -T sherpa-db \
       pg_restore -U sherpa -d sherpa --clean --if-exists < sherpa.dump
     ```
   - Restaurar media si se reemplazó.
   - Arrancar `sherpa` y ejecutar `manage.py check`.

4. **Revertir el Compose compartido**
   - Restaurar la copia previa o retirar los servicios `sherpa`/`sherpa-db`.
   - `docker compose up -d` para recargar Traefik.
   - Los demás servicios no se reinician ni modifican.

## 5. Comprobaciones en el servidor

- `docker compose config` sin errores.
- `sherpa-db` healthy y `sherpa` running.
- `manage.py check` sin issues.
- `showmigrations` con `acceso.0001_initial`, `acceso.0002_*` y `cartografia`
  aplicadas.
- `DEBUG=False`.
- `/` y `/cartografia/` sin sesión redirigen a `/login/`.
- `/login/` no revela si el correo existe.
- `/login/` muestra el widget Turnstile; un token inválido, vencido, reutilizado
  o un fallo de Cloudflare no produce envío a Mailgun.
- La cabecera CSP contiene `https://challenges.cloudflare.com` y conserva
  `https://maps.google.com` y `https://www.google.com`.
- Solicitud real de enlace y recepción en el buzón piloto.
- GET de confirmación no consume; POST con CSRF sí consume.
- Reuso, expiración a los 15 minutos (incluido el límite exacto), cuenta
  desactivada y canje simultáneo rechazados.
- La sesión vence ocho horas después del ingreso, también en el servidor;
  al volver a una ruta protegida aparece el aviso correspondiente.
- `/admin`, `/admin/` y `/admin/login/` piden BasicAuth en Traefik; después
  Django Admin conserva login y permisos; `/login/` y Cartografía no piden
  BasicAuth.
- Páginas, endpoints de datos, PDFs y ZIP sin sesión no entregan contenido.
- ZIP PUSINEX sin `generate_pusinex_packages`: 403.
- PDFs sin `view_pusinex`/`view_seccion`: 403.
- `/media/pusinex/...` no se sirve directamente.
- `/static/`, `/static/css/`, `/media/` y `/assets/` no devuelven listados;
  `/assets/` no existe; los estáticos legítimos siguen respondiendo `200`.
- Logs sin token ni secreto de Turnstile; token solo en el fragmento del correo
  y guardado como hash.
- Rate limit por correo e IP activo.
- Límite diario global, límite diario por correo y enfriamiento de 120 s
  activos; `MagicLinkQuota` refleja reservas y aceptados.
- Un fallo de Mailgun deja la solicitud en `failed`, libera la reserva y no
  incrementa los aceptados.
- Router de Traefik desactivado durante el piloto y activo al final.
- Certificado TLS correcto al activar el dominio.

## 6. Pendientes externos

- Confirmar entrega de `tlax.net` a `ine.mx`. Hasta entonces, el piloto se hace
  con un buzón alternativo autorizado.
- Incorporar la CA de Cloudflare Gateway a la imagen o montar el bundle de CA
  para que Mailgun no falle con `SSLCertVerificationError`.
- Programar `python manage.py limpiar_acceso` (por ejemplo, semanal) para borrar
  solicitudes y tokens antiguos.
- La redirección automática de la dirección de intranet anterior a
  `sgc.tlax.net` queda fuera de esta entrega.

## 7. Cadena de proxies confiables (X-Forwarded-For)

`apps/acceso/views.py` solo acepta `X-Forwarded-For` cuando `REMOTE_ADDR`
pertenece a `TRUSTED_PROXY_IPS`. La cadena se recorre de derecha a izquierda y
se descarta cada salto que también sea un proxy confiable. Por defecto se
confían únicamente loopback y redes privadas (Docker); en producción hay que
definir en `sherpa.env` la subred real de la red `web-proxy` (por ejemplo,
obtenida con `docker network inspect web-proxy`) y, si el tráfico entra por
Cloudflare, los rangos oficiales vigentes de Cloudflare.

Además, Traefik debe mantener `forwardedHeaders.insecure=false` y declarar en
`entryPoints.websecure.forwardedHeaders.trustedIPs` los rangos de Cloudflare (o
del proxy de entrada real). Sin esa configuración de Traefik, Django verá la IP
del salto más cercano; no debe activarse `insecure=true`. Estos valores de
producción deben confirmarse antes de desplegar y no se asumen en el código.

## 8. Endurecimiento del socket Docker (propuesta pendiente)

Montar `/var/run/docker.sock` con `:ro` no restringe las operaciones de
escritura de la API Docker: el socket es un canal IPC y el flag de solo lectura
del bind mount no impide operaciones como crear contenedores o montar rutas del
host. La propuesta es interponer un proxy de socket con allowlist (por ejemplo
`tecnativa/docker-socket-proxy`) en la red interna de `web-proxy`:

- El proxy es el único servicio que monta `/var/run/docker.sock`.
- Variables mínimas para el proveedor Docker de Traefik: `CONTAINERS=1`,
  `EVENTS=1`, `NETWORKS=1` y `VERSION=1`; `POST=0`, `EXEC=0`, `IMAGES=0`,
  `VOLUMES=0`, `SECRETS=0`, `SERVICES=0`, `TASKS=0`, `SWARM=0`.
- Traefik usa `DOCKER_HOST=tcp://docker-socket-proxy:2375` y deja de montar el
  socket directamente.
- El proxy no publica puertos y solo comparte una red interna con los
  consumidores autorizados. Si otros servicios necesitan permisos distintos,
  conviene un proxy por consumidor; un proxy compartido expone el mismo conjunto
  de lectura a todos los contenedores conectados.
- Verificación: Traefik descubre rutas tras crear/renombrar un contenedor de
  prueba; desde otro contenedor `GET /containers/json` responde permitido y
  `POST /containers/create` responde `403`.
- Reversión: restaurar el volumen del socket en Traefik y el `DOCKER_HOST`
  anterior, recrear únicamente Traefik y comprobar que los routers existentes
  vuelven a descubrirse. No se ha aplicado ningún cambio de infraestructura.
