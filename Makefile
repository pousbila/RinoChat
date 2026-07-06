# ─────────────────────────────────────────────────────────────
# Makefile — Raccourcis Docker pour RinoChat
# ─────────────────────────────────────────────────────────────
# Usage : make <command>
#
# Architecture : Multi-stage build (un seul Dockerfile avec 3 étapes)
#   - base : dépendances communes
#   - development : pour le dev local (hot reload via volume)
#   - production : pour la prod (code figé dans l'image)
#
# Commandes disponibles :
#   make help              - Affiche cette aide
#   make build-dev         - Construit l'image de développement
#   make build-prod        - Construit l'image de production
#   make up                - Démarre les conteneurs (mode dev)
#   make down              - Arrête les conteneurs
#   make restart           - Redémarre les conteneurs
#   make logs              - Affiche les logs des conteneurs
#   make logs-web          - Affiche les logs du conteneur web
#   make shell             - Ouvre un shell dans le conteneur web
#   make db-shell          - Ouvre un shell PostgreSQL
#   make redis-cli         - Ouvre un shell Redis
#   make migrate           - Applique les migrations Django
#   make makemigrations    - Crée les migrations Django
#   make createsuperuser   - Crée un superuser Django
#   make collectstatic     - Collecte les fichiers statiques
#   make test              - Lance les tests pytest
#   make clean             - Nettoie les conteneurs et volumes
#   make ps                - Liste les conteneurs actifs
# ─────────────────────────────────────────────────────────────

.PHONY: help build-dev build-prod up down restart logs logs-web shell db-shell redis-cli migrate makemigrations createsuperuser collectstatic test clean ps

help:
	@echo "Commandes disponibles :"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

build-dev: ## Construit l'image de développement (target: development)
	docker build -f docker/Dockerfile --target development -t rinochat:dev .

build-prod: ## Construit l'image de production (target: production)
	docker build -f docker/Dockerfile --target production -t rinochat:prod .

up: ## Démarre les conteneurs en mode développement (avec hot reload)
	docker compose up -d

down: ## Arrête les conteneurs
	docker compose down

restart: ## Redémarre les conteneurs
	docker compose restart

logs: ## Affiche les logs de tous les conteneurs
	docker compose logs -f

logs-web: ## Affiche les logs du conteneur web uniquement
	docker compose logs -f web

shell: ## Ouvre un shell bash dans le conteneur web
	docker compose exec web bash

db-shell: ## Ouvre un shell PostgreSQL (psql)
	docker compose exec db psql -U ${POSTGRES_USER} -d ${POSTGRES_DB}

redis-cli: ## Ouvre un shell Redis
	docker compose exec redis redis-cli

migrate: ## Applique les migrations Django
	docker compose exec web python manage.py migrate

makemigrations: ## Crée les migrations Django
	docker compose exec web python manage.py makemigrations

createsuperuser: ## Crée un superuser Django
	docker compose exec web python manage.py createsuperuser

collectstatic: ## Collecte les fichiers statiques
	docker compose exec web python manage.py collectstatic --noinput

test: ## Lance les tests pytest (tous)
	docker compose exec -e DJANGO_SETTINGS_MODULE=config.settings.test web pytest

test-auth: ## Lance uniquement les tests d'authentification
	docker compose exec -e DJANGO_SETTINGS_MODULE=config.settings.test web pytest accounts/tests/test_auth.py -v

clean: ## Arrête et supprime conteneurs, réseaux, volumes
	docker compose down -v

ps: ## Liste les conteneurs actifs
	docker compose ps
