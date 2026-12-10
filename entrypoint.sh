#!/bin/sh
set -e

python manage.py collectstatic --noinput

until python manage.py migrate --noinput; do
  echo "Base de datos no disponible; reintentando en 3s..."
  sleep 3
done

exec gunicorn core.wsgi:application \
  --name sherpa \
  --workers 3 \
  --bind 0.0.0.0:8000 \
  --access-logfile - \
  --error-logfile -
