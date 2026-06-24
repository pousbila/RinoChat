# ─────────────────────────────────────────────────────────────
# Dockerfile — RinoChat
# ─────────────────────────────────────────────────────────────
# Image utilisée pour les 3 services Django dans docker-compose.yml :
#   - web         : serveur Daphne (HTTP + WebSocket)
#   - celery      : worker Celery (tâches async)
#   - celery-beat : planificateur Celery (tâches périodiques)
#
# Build : docker compose build
# ─────────────────────────────────────────────────────────────

# Image de base Python 3.12 allégée (slim = sans outils de dev inutiles)
FROM python:3.12-slim

# PYTHONDONTWRITEBYTECODE : n'écrit pas les fichiers .pyc dans l'image
# (inutiles en conteneur, économise de l'espace)
ENV PYTHONDONTWRITEBYTECODE=1

# PYTHONUNBUFFERED : affiche les logs Python immédiatement dans la console
# (sans mise en tampon) — important pour voir les erreurs en temps réel
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Installation des dépendances système nécessaires à la compilation :
#   - build-essential : compilateur C (requis par certains packages Python)
#   - libpq-dev       : headers PostgreSQL (requis par psycopg[binary])
# --no-install-recommends : évite d'installer des packages non essentiels
# rm -rf /var/lib/apt/lists/* : nettoie le cache apt pour réduire la taille de l'image
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copie requirements.txt séparément pour bénéficier du cache Docker :
# si requirements.txt n'a pas changé, cette couche est réutilisée
# même si le code source a changé.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copie tout le code source dans le conteneur
COPY . .

# Rend le script d'entrée exécutable (nécessaire sur Linux)
RUN chmod +x docker/entrypoint.sh

# entrypoint.sh exécute les migrations et collectstatic avant de démarrer
# le serveur (voir docker/entrypoint.sh)
ENTRYPOINT ["docker/entrypoint.sh"]

# Commande par défaut : Daphne sert HTTP + WebSocket sur le port 8000.
# Surchargée dans docker-compose.yml pour celery et celery-beat.
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
