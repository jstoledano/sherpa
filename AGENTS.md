# Memoria del proyecto

## Despliegue

- URL objetivo del proyecto: https://sgc.tlax.net/
- Cuando se implementen pruebas y producción, agregar `sherpa` al `docker-compose.yml` compartido de la infraestructura. El usuario indicará el momento.
- Archivo completo del `docker-compose.yml` compartido de infraestructura: @docs/infra/docker-compose.yml
- No modificar ni agregar `sherpa` a ese archivo hasta que el usuario lo indique.
- No reconstruir ni recrear la imagen/servicio de Sherpa automáticamente; hacerlo solo cuando el usuario lo ordene de forma explícita.

## Entorno de Sherpa

- La fuente canónica de variables es `/home/javier/.sherpa_env`; usa líneas con `export`.
- El Compose compartido consume `/home/javier/Red-Toledana/sherpa.env` mediante `env_file`, en formato plano `VAR=valor`.
- Cuando `~/.sherpa_env` cambie, sincronizar antes de reconstruir:
  `sed 's/^export //' /home/javier/.sherpa_env > /home/javier/Red-Toledana/sherpa.env` y `chmod 600 /home/javier/Red-Toledana/sherpa.env`.
- Sincronizado el 2026-12-16 con Turnstile y cuotas: `CLOUDFLARE_SITE_KEY`, `CLOUDFLARE_SECRET_KEY`, `MAGIC_LINK_DAILY_GLOBAL_LIMIT=30`, `MAGIC_LINK_DAILY_PER_EMAIL_LIMIT=4`, `MAGIC_LINK_EMAIL_COOLDOWN_SECONDS=120`.
- No imprimir ni registrar valores secretos. Verificar solo presencia de claves.
- No modificar el `docker-compose.yml` compartido para estas variables: `env_file` ya las transmite al servicio `sherpa`.
