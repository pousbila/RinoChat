# ─────────────────────────────────────────────────────────────
# Dockerfile — Multi-stage build pour RinoChat
# ─────────────────────────────────────────────────────────────
# Ce fichier contient TOUTES les étapes de build (base, dev, prod).
# On utilise --target pour choisir l'étape à construire.
#
# En DEV  : docker build --target development -t rinochat:dev .
# En PROD : docker build --target production -t rinochat:prod .
#
# Avantages :
#   - Un seul fichier à maintenir
#   - Partage du cache entre dev et prod (étape base commune)
#   - Pas d'étape manuelle intermédiaire
#   - BuildKit optimise automatiquement le cache
# ─────────────────────────────────────────────────────────────

# ── Étape 1 : Base (dépendances communes) ─────────────────────
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY docker/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh

# ── Étape 2 : Development ─────────────────────────────────────
FROM base AS development

# En dev, on ne copie PAS le code (monté via volume dans docker-compose)
# L'entrypoint reste le même
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# ── Étape 3 : Production ───────────────────────────────────────
FROM base AS production

# Copie du code source dans l'image (pas de volume en prod)
COPY . .

# Utilisateur non-root (sécurité)
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser
RUN mkdir -p /app/staticfiles /app/media \
    && chown -R appuser:appgroup /app

USER appuser

# Collecte des statiques au build
RUN python manage.py collectstatic --noinput

ENTRYPOINT ["/entrypoint.sh"]
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]

EXPOSE 8000
