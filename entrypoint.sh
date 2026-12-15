#!/bin/sh
set -e

crear_indices() {
  for raiz in /app/staticfiles /app/apps/media; do
    [ -d "$raiz" ] || continue
    find "$raiz" -type d -exec sh -c '
      for directorio in "$@"; do
        if [ ! -e "$directorio/index.html" ]; then
          : > "$directorio/index.html"
        fi
      done
    ' sh {} +
  done
}

python manage.py collectstatic --noinput
crear_indices

until python manage.py migrate --noinput; do
  echo "Base de datos no disponible; reintentando en 3s..."
  sleep 3
done

exec gunicorn core.wsgi:application \
  --name sherpa \
  --workers 3 \
  --timeout 300 \
  --bind 0.0.0.0:8000 \
  --access-logfile - \
  --error-logfile -
