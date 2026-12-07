"""
Base Django settings — RinoChat
================================
Partagé par tous les environnements (development, production, test).
Chaque environnement importe ce fichier via `from .base import *`
et surcharge uniquement ce dont il a besoin.

Variables d'environnement requises (voir .env.example) :
  - SECRET_KEY        : clé secrète Django (obligatoire en production)
  - DATABASE_URL      : URL PostgreSQL complète (ou POSTGRES_* séparés)
  - REDIS_URL         : URL Redis pour Channels et le cache
  - CELERY_BROKER_URL : URL Redis pour le broker Celery
  - EMAIL_HOST_USER / EMAIL_HOST_PASSWORD : credentials SMTP Brevo
"""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

# Charge les variables du fichier .env à la racine du projet.
# En production (Docker/Railway), les variables sont injectées directement
# dans l'environnement — load_dotenv() est sans effet si elles existent déjà.
load_dotenv()

# Racine du projet : remonte de config/settings/ → config/ → racine
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ─────────────────────────────────────────────
# Sécurité
# ─────────────────────────────────────────────

# Clé secrète Django utilisée pour les sessions, CSRF, signatures.
# La valeur par défaut "insecure" est volontairement invalide en production.
# En prod, SECRET_KEY doit être une chaîne aléatoire de 50+ caractères.
SECRET_KEY = os.getenv("SECRET_KEY", "django-insecure-change-me")

# DEBUG est lu depuis l'environnement pour éviter de l'activer accidentellement
# en production. Valeurs acceptées : "true", "1", "yes".
DEBUG = os.getenv("DEBUG", "False").lower() in ("true", "1", "yes")

# Liste des hôtes autorisés à servir l'application.
# Lue depuis ALLOWED_HOSTS (virgule-séparée) pour faciliter la configuration
# sans modification de code.
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

# ─────────────────────────────────────────────
# Applications installées
# ─────────────────────────────────────────────

INSTALLED_APPS = [
    # daphne doit être en premier pour gérer le serveur ASGI (HTTP + WebSocket)
    "daphne",

    # Apps Django standard
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Packages tiers
    "corsheaders",          # Gestion stricte des origines CORS (mobile/externe)
    "rest_framework",       # API REST (DRF)
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",      # Schéma OpenAPI 3 + Swagger UI
    "channels",             # WebSocket via Django Channels
    "django_celery_beat",   # Planificateur Celery (tâches périodiques en base)

    # Apps internes RinoChat (ordre : core en premier car importé par les autres)
    "core",          # utilitaires partagés, permissions, mixins
    "accounts",      # User, auth, profil, UserSettings
    "chat",          # Conversation, Message, ConversationParticipant, consumers WS
    "statuses",      # Status éphémère 24h, StatusView
    "communities",   # Community, CommunityMember
    "moderation",    # BlockedUser, règles de blocage
]

# ─────────────────────────────────────────────
# Middleware
# ─────────────────────────────────────────────

MIDDLEWARE = [
    # Ajoute les en-têtes de sécurité HTTP (HSTS, XSS protection, etc.)
    "django.middleware.security.SecurityMiddleware",
    # En-têtes CORS pour les clients API mobiles / externes
    "corsheaders.middleware.CorsMiddleware",
    # Gestion des sessions utilisateur (cookie de session)
    "django.contrib.sessions.middleware.SessionMiddleware",
    # Normalisation des URLs (trailing slash, etc.)
    "django.middleware.common.CommonMiddleware",
    # Protection CSRF sur toutes les requêtes mutantes (POST, PUT, DELETE)
    "django.middleware.csrf.CsrfViewMiddleware",
    # Attache request.user à partir de la session
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Gestion des messages flash (success, error, warning)
    "django.contrib.messages.middleware.MessageMiddleware",
    # Empêche le clickjacking via l'en-tête X-Frame-Options
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Middleware custom : met à jour User.last_seen_at à chaque requête HTTP
    # Défini dans core/middleware/last_seen.py
    "core.middleware.last_seen.LastSeenMiddleware",
    # Middleware i18n : applique UserSettings.language (fr / en)
    "core.middleware.locale.UserLocaleMiddleware",
]

ROOT_URLCONF = "config.urls"

# ─────────────────────────────────────────────
# Templates
# ─────────────────────────────────────────────

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Dossier global templates/ à la racine (base.html, partials/, etc.)
        "DIRS": [BASE_DIR / "templates"],
        # Cherche aussi les templates dans app/templates/ de chaque app installée
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                # Injecte `request` dans tous les templates (accès à request.user, etc.)
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                # Injecte les messages flash dans tous les templates
                "django.contrib.messages.context_processors.messages",
                "chat.context_processors.unread_counts",
            ],
        },
    },
]

# Point d'entrée WSGI (déploiement sans WebSocket)
WSGI_APPLICATION = "config.wsgi.application"
# Point d'entrée ASGI (HTTP + WebSocket via Daphne/Channels)
ASGI_APPLICATION = "config.asgi.application"

# ─────────────────────────────────────────────
# Base de données
# ─────────────────────────────────────────────

# Construction de l'URL de connexion PostgreSQL depuis les variables d'environnement.
# Si DATABASE_URL est définie dans .env, elle prend la priorité.
# Sinon, on reconstruit l'URL depuis les variables POSTGRES_* séparées.
_db_default = (
    f"postgres://{os.getenv('POSTGRES_USER', 'rinchat')}"
    f":{os.getenv('POSTGRES_PASSWORD', 'rinchat')}"
    f"@{os.getenv('POSTGRES_HOST', 'localhost')}"
    f":{os.getenv('POSTGRES_PORT', '5432')}"
    f"/{os.getenv('POSTGRES_DB', 'rinchat')}"
)
DATABASES = {
    # conn_max_age=600 : réutilise les connexions DB pendant 10 min (performances)
    # Évite d'ouvrir une nouvelle connexion à chaque requête HTTP.
    "default": dj_database_url.config(default=_db_default, conn_max_age=600)
}

# ─────────────────────────────────────────────
# Authentification
# ─────────────────────────────────────────────

# Modèle User custom dans accounts/ (email comme identifiant, pas username)
AUTH_USER_MODEL = "accounts.User"

# Validateurs de mot de passe Django standard
AUTH_PASSWORD_VALIDATORS = [
    # Rejette les mots de passe trop similaires aux infos personnelles
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    # Longueur minimale (8 caractères par défaut)
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    # Rejette les mots de passe trop courants (liste noire)
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    # Rejette les mots de passe entièrement numériques
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Redirections après login/logout
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/chat/"             # Après connexion → liste des conversations
LOGOUT_REDIRECT_URL = "/accounts/login/"  # Après déconnexion → page de login

# Sessions persistantes : 30 jours d'inactivite maximum (PRD AUTH-02).
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
PASSWORD_RESET_TIMEOUT = 60 * 60

# ─────────────────────────────────────────────
# Internationalisation
# ─────────────────────────────────────────────

LANGUAGE_CODE = "fr"
LANGUAGES = [
    ("fr", "Français"),
    ("en", "English"),
]
# UTC en base pour éviter les ambiguïtés de fuseau horaire.
# La conversion en heure locale se fait dans les templates si nécessaire.
TIME_ZONE = "UTC"
USE_I18N = True   # Activer les traductions Django
USE_TZ = True     # Stocker toutes les dates en UTC (aware datetimes)

# ─────────────────────────────────────────────
# Fichiers statiques et médias
# ─────────────────────────────────────────────

# URL publique des fichiers statiques (CSS, JS, images du projet)
STATIC_URL = os.getenv("STATIC_URL", "/static/")
# Dossier source des statiques en développement
STATICFILES_DIRS = [BASE_DIR / "static"]
# Dossier de collecte pour `collectstatic` en production
STATIC_ROOT = BASE_DIR / "staticfiles"

# URL publique des fichiers uploadés par les utilisateurs (avatars, pièces jointes)
MEDIA_URL = os.getenv("MEDIA_URL", "/media/")
# Dossier de stockage des médias sur le serveur (ou S3/MinIO si USE_S3=True)
MEDIA_ROOT = BASE_DIR / "media"
USE_S3 = os.getenv("USE_S3", "False").lower() in ("true", "1", "yes")
if USE_S3:
    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_STORAGE_BUCKET_NAME = os.getenv("AWS_STORAGE_BUCKET_NAME", "rinochat-media")
    AWS_S3_REGION_NAME = os.getenv("AWS_S3_REGION_NAME", "us-east-1")
    AWS_S3_ENDPOINT_URL = os.getenv("AWS_S3_ENDPOINT_URL") or None
    AWS_S3_FILE_OVERWRITE = False
    AWS_DEFAULT_ACL = None
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

# CORS (API mobile / frontends externes)
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:8001").split(",")
    if origin.strip()
]
CORS_ALLOW_CREDENTIALS = True

# WebRTC STUN/TURN (appels audio/vidéo V2.2)
WEBRTC_STUN_URL = os.getenv("WEBRTC_STUN_URL", "stun:stun.l.google.com:19302")
WEBRTC_TURN_URL = os.getenv("WEBRTC_TURN_URL", "")
WEBRTC_TURN_USERNAME = os.getenv("WEBRTC_TURN_USERNAME", "")
WEBRTC_TURN_CREDENTIAL = os.getenv("WEBRTC_TURN_CREDENTIAL", "")

# Type de clé primaire par défaut pour les modèles sans PK explicite
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ─────────────────────────────────────────────
# Email
# ─────────────────────────────────────────────

# Backend par défaut : console (affiche les emails dans le terminal en dev).
# Surchargé dans development.py (console) et production.py (smtp).
# Note : sous Daphne/Docker, console.EmailBackend écrit sur sys.stdout
# qui n'est pas capturé par Docker logs. Utiliser locmem ou filebased en dev.
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_FILE_PATH = os.getenv("EMAIL_FILE_PATH", str(BASE_DIR / "media" / "emails"))
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.brevo.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", 587))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = True  # Chiffrement TLS obligatoire pour l'envoi SMTP
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "noreply@rinchat.local")

# ─────────────────────────────────────────────
# Django REST Framework
# ─────────────────────────────────────────────

REST_FRAMEWORK = {
    # Session Cookie HttpOnly (web) + Bearer JWT (mobile / bots)
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    # Toutes les vues API nécessitent une authentification par défaut
    # Surcharger avec AllowAny sur les endpoints publics (register, login)
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # Pagination par numéro de page (offset) pour les listes.
    # Les messages utilisent une pagination par curseur définie dans core/pagination.py
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "RinoChat API",
    "DESCRIPTION": "API REST & temps réel RinoChat V2 (web & mobile).",
    "VERSION": "2.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ─────────────────────────────────────────────
# Django Channels (WebSocket)
# ─────────────────────────────────────────────

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Channel layer Redis : permet le broadcast entre plusieurs workers/processus.
# Un message envoyé par worker A est reçu par tous les consumers du groupe
# (ex. : tous les participants d'une conversation).
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [REDIS_URL],
        },
    },
}

# ─────────────────────────────────────────────
# Celery (tâches asynchrones)
# ─────────────────────────────────────────────

# Broker : Redis DB 1 (séparé du channel layer DB 0 pour éviter les conflits)
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
# Backend de résultats : Redis DB 2 (stocke les résultats des tâches)
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
# Sérialisation JSON uniquement (plus sûr que pickle)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
# Fuseau horaire des tâches planifiées aligné sur Django
CELERY_TIMEZONE = TIME_ZONE
# Planificateur persistant en base (django_celery_beat) :
# les schedules sont modifiables depuis l'admin Django sans redéploiement
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
