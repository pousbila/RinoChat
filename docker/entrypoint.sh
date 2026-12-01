#!/bin/sh
# entrypoint.sh — Point d'entrée Docker pour tous les services RinoChat.
# Toutes les variables (POSTGRES_*) sont injectées par docker-compose depuis .env.
# Aucun fallback hardcodé ici pour éviter les incohérences.
set -e

echo "Waiting for PostgreSQL at ${POSTGRES_HOST}:${POSTGRES_PORT}..."
until python -c "
import psycopg
psycopg.connect(
    host='${POSTGRES_HOST}',
    port='${POSTGRES_PORT}',
    user='${POSTGRES_USER}',
    password='${POSTGRES_PASSWORD}',
    dbname='${POSTGRES_DB}',
)
" 2>/dev/null; do
  sleep 1
done
echo "PostgreSQL is ready."

# Migrations et collectstatic sur web (daphne en prod, runserver en dev).
# Les workers Celery démarrent après que web a migré — la base est déjà à jour.
if [ "$1" = "daphne" ] || [ "$1" = "python" ]; then
  echo "Running migrations..."
  python manage.py migrate --noinput

  echo "Ensuring default superuser exists..."
  python manage.py create_default_superuser

  echo "Collecting static files..."
  python manage.py collectstatic --noinput 2>/dev/null || true
fi

exec "$@"
