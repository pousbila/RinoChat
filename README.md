# RinoChat

Application de messagerie instantanée (type WhatsApp) développée en Django pur.

## Stack

- Django 5
- Django Channels (WebSocket chat)
- PostgreSQL
- Redis
- Celery

## Démarrage rapide

```bash
cp .env.example .env
docker compose up -d db redis
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Documentation

- [PRD.md](PRD.md) — exigences produit V1
- [SCHEMA.md](SCHEMA.md) — schéma de base de données

## Tests

```bash
pytest
```
