# Architecture — RinoChat

## 1. Approche hybride Django

RinoChat utilise Django en mode **hybride** : vues HTML classiques (SSR) pour la navigation et les pages, Django REST Framework pour les endpoints API consommés par le JS côté client, et Django Channels pour le temps réel.

Ce choix évite la complexité d'un SPA découplé (Next.js, React standalone) tout en restant performant : le rendu initial est serveur, les interactions dynamiques (chat, indicateurs de lecture) sont gérées en JS minimal via WebSocket ou fetch.

## 2. Séparation `chat/` vs `communities/`

| App | Contient | Raison |
|-----|----------|--------|
| `chat/` | `Conversation` (direct + group), `Message`, `ConversationParticipant`, consumers WebSocket | Le chat groupe est une conversation privée sur invitation — même modèle, même WebSocket, même logique de permission que le 1-to-1 |
| `communities/` | `Community`, `CommunityMember` | La communauté est une entité métier distincte avec découverte publique, rôles propres (owner/moderator/member), adhésion sur demande et modération — elle possède une `Conversation` de type `community` mais la gère indépendamment |

**Règle clé :** `chat/` ne connaît pas `Community`. `communities/` crée et référence une `Conversation`, mais délègue la messagerie à `chat/`.

## 3. WebSocket uniquement pour le chat

Le WebSocket est limité à `/ws/chat/<conversation_id>/` pour trois raisons :

1. **Coût de connexion** — chaque WebSocket maintient une connexion ouverte sur le Channel layer Redis. Multiplier les canaux (statuts, présence globale, notifications) sans charge justifiée gaspille des ressources.
2. **Complexité** — gérer la reconnexion, l'authentification et la resynchronisation sur plusieurs canaux parallèles en V1 est hors scope.
3. **Alternatives suffisantes** — les statuts se rafraîchissent au chargement de page + notification in-app via le canal chat actif. La présence globale est couverte par `last_seen_at` mis à jour via middleware HTTP.

## 4. Celery pour l'expiration des statuts

Les statuts éphémères (24 h) et le nettoyage associé ne peuvent pas être gérés à la requête HTTP :

- **Déclenchement temporel** — l'expiration se produit indépendamment de toute activité utilisateur.
- **Suppression de fichiers** — effacer les médias du stockage (local ou S3) est une opération I/O bloquante, à ne jamais exécuter dans le cycle requête/réponse.
- **Anonymisation différée** — les `StatusView` sont conservées 7 jours puis anonymisées ; un worker Celery planifié (`beat`) est le seul mécanisme fiable pour ce type de tâche récurrente.

| Tâche | Fréquence |
|-------|-----------|
| `expire_statuses` | Toutes les heures |
| `cleanup_status_views` | Quotidien |
| `process_account_deletion` | Quotidien |

---

## 5. Arborescence complète du projet

> Chaque fichier est décrit brièvement. Les `__init__.py` servent uniquement à faire d'un dossier un module Python — ils ne sont pas listés individuellement sauf s'ils ont un rôle d'export explicite.

```
RinoChat/
│
├── AGENT.md                        ← Règles universelles pour tout agent IA (lire en premier)
├── PRD.md                          ← Product Requirements Document — fonctionnalités V1
├── SCHEMA.md                       ← Schéma de base de données (diagramme Mermaid ERD)
├── README.md                       ← Démarrage rapide du projet
├── manage.py                       ← Point d'entrée CLI Django
├── requirements.txt                ← Dépendances Python du projet
├── pytest.ini                      ← Configuration pytest (chemins, options)
├── docker-compose.yml              ← Orchestration locale (Django, PostgreSQL, Redis, Celery)
├── .env.example                    ← Modèle de variables d'environnement à copier en .env
├── .gitignore                      ← Fichiers exclus du dépôt Git
├── .cursorrules                    ← Règles de l'éditeur Cursor (ignoré par l'agent)
│
├── config/                         ← Configuration centrale du projet Django
│   ├── settings/
│   │   ├── base.py                 ← Settings communs à tous les environnements
│   │   ├── development.py          ← Settings dev (DEBUG=True, SQLite optionnel)
│   │   ├── production.py           ← Settings prod (HTTPS, S3, Redis managé)
│   │   └── test.py                 ← Settings pour pytest (base de données de test)
│   ├── asgi.py                     ← Point d'entrée ASGI — gère HTTP + WebSocket (Channels)
│   ├── wsgi.py                     ← Point d'entrée WSGI — HTTP classique (déploiement sans WS)
│   ├── celery.py                   ← Initialisation de l'application Celery
│   ├── routing.py                  ← Routage WebSocket global (inclut chat/routing.py)
│   └── urls.py                     ← URLs racine du projet (inclut les urls.py de chaque app)
│
├── core/                           ← Utilitaires partagés — importable par toutes les apps
│   ├── middleware/
│   │   └── last_seen.py            ← Middleware qui met à jour User.last_seen_at à chaque requête HTTP
│   ├── mixins/
│   │   └── timestamped.py          ← Mixin abstrait ajoutant created_at / updated_at à un modèle
│   ├── permissions/
│   │   ├── base.py                 ← Permission de base IsAuthenticated étendue
│   │   └── conversation.py        ← Permission objet : vérifie que l'utilisateur est membre de la conversation
│   ├── storage/
│   │   └── backends.py             ← Backend de stockage configurable (local en dev, S3 en prod)
│   ├── enums.py                    ← Tous les TextChoices du projet (ConversationType, MessageStatus, etc.)
│   ├── exceptions.py               ← Exceptions métier personnalisées (ex. ConversationFull)
│   ├── pagination.py               ← Pagination par curseur pour les messages
│   └── validators.py               ← Validateurs réutilisables (MIME, taille fichier, etc.)
│
├── accounts/                       ← Gestion des utilisateurs, authentification et profil
│   ├── models/
│   │   ├── user.py                 ← Modèle User custom (email comme identifiant, display_name, avatar, bio)
│   │   └── user_settings.py        ← Modèle UserSettings (1-to-1 avec User) — notifications, confidentialité, font_family
│   ├── serializers/
│   │   ├── auth.py                 ← Serializers inscription / connexion
│   │   ├── profile.py              ← Serializer lecture/mise à jour du profil public
│   │   └── settings.py             ← Serializer préférences (notifications, confidentialité)
│   ├── services/
│   │   ├── auth.py                 ← Logique inscription, connexion, reset mot de passe
│   │   ├── profile.py              ← Logique mise à jour profil, upload avatar
│   │   └── account_deletion.py     ← Logique suppression de compte (anonymisation différée)
│   ├── views/
│   │   ├── auth.py                 ← Vues login, register, logout, password reset
│   │   ├── profile.py              ← Vue profil utilisateur
│   │   └── settings.py             ← Vue paramètres (notifications, confidentialité, police)
│   ├── forms/
│   │   ├── auth.py                 ← Formulaires Django inscription / connexion
│   │   └── profile.py              ← Formulaire mise à jour profil
│   ├── tests/
│   │   ├── test_auth.py            ← Tests inscription, connexion, reset mot de passe
│   │   ├── test_profile.py         ← Tests mise à jour profil et avatar
│   │   └── test_settings.py        ← Tests préférences notifications et confidentialité
│   ├── admin.py                    ← Enregistrement User et UserSettings dans l'admin Django
│   ├── apps.py                     ← Configuration de l'app (nom, signal d'import)
│   ├── signals.py                  ← Signal post_save User → création automatique UserSettings
│   ├── tasks.py                    ← Tâche Celery process_account_deletion
│   └── urls.py                     ← Routes /auth/, /profile/, /settings/
│
├── chat/                           ← Conversations (direct + groupe), messages, WebSocket
│   ├── models/
│   │   ├── conversation.py         ← Modèle Conversation (type: direct|group|community, pinned_message)
│   │   ├── message.py              ← Modèle Message (content, attachment, status, search_vector)
│   │   └── participant.py          ← Modèle ConversationParticipant (role, muted_until)
│   ├── serializers/
│   │   ├── conversation.py         ← Serializer liste et détail d'une conversation
│   │   ├── group.py                ← Serializer création et gestion de groupe
│   │   ├── message.py              ← Serializer message (envoi, lecture, statut)
│   │   └── participant.py          ← Serializer participant (ajout, retrait, rôle)
│   ├── services/
│   │   ├── conversation.py         ← Création conversation directe, récupération ou création
│   │   ├── group.py                ← Création groupe, ajout/retrait membres, lien d'invitation
│   │   ├── message.py              ← Envoi message, mise à jour statut delivered/read
│   │   └── search.py               ← Recherche full-text sur Message.search_vector (PostgreSQL)
│   ├── views/
│   │   ├── conversation.py         ← Vues liste conversations, détail, création directe
│   │   ├── group.py                ← Vues création groupe, gestion membres
│   │   └── message.py              ← Vues historique messages, upload fichier
│   ├── tests/
│   │   ├── test_consumer.py        ← Tests WebSocket (WebsocketCommunicator) — envoi, delivery, typing
│   │   ├── test_conversation.py    ← Tests création et accès aux conversations
│   │   ├── test_group.py           ← Tests groupes (création, invitation, rôles)
│   │   └── test_message.py         ← Tests envoi message, statuts, recherche
│   ├── consumers.py                ← ChatConsumer WebSocket — reçoit/envoie les événements temps réel
│   ├── permissions.py              ← Permission IsConversationMember (vérifie l'appartenance)
│   ├── routing.py                  ← Route WebSocket : /ws/chat/<conversation_id>/
│   ├── admin.py                    ← Enregistrement Conversation, Message dans l'admin
│   ├── apps.py                     ← Configuration de l'app
│   ├── signals.py                  ← Signaux (ex. mise à jour updated_at conversation à chaque message)
│   └── urls.py                     ← Routes /conversations/, /groups/, /messages/
│
├── statuses/                       ← Statuts éphémères 24 h
│   ├── models/
│   │   ├── status.py               ← Modèle Status (type: text|image|video, expires_at, background_color)
│   │   └── status_view.py          ← Modèle StatusView (qui a vu quel statut, viewed_at)
│   ├── serializers/
│   │   ├── status.py               ← Serializer création et lecture statut
│   │   └── status_view.py          ← Serializer enregistrement d'une vue
│   ├── services/
│   │   ├── status.py               ← Création statut, récupération feed contacts
│   │   └── visibility.py           ← Calcul des contacts éligibles à voir un statut (respect confidentialité)
│   ├── views/
│   │   ├── status.py               ← Vues feed statuts, création, suppression
│   │   └── status_view.py          ← Vue enregistrement d'une vue (POST /statuses/<id>/view/)
│   ├── tests/
│   │   ├── test_status.py          ← Tests création, visibilité, expiration
│   │   └── test_tasks.py           ← Tests tâches Celery (expire_statuses, cleanup_status_views)
│   ├── tasks.py                    ← Tâches Celery : expire_statuses (horaire), cleanup_status_views (quotidien)
│   ├── admin.py                    ← Enregistrement Status dans l'admin
│   ├── apps.py                     ← Configuration de l'app
│   └── urls.py                     ← Routes /statuses/, /statuses/<id>/view/
│
├── communities/                    ← Communautés thématiques (entité distincte des groupes)
│   ├── models/
│   │   ├── community.py            ← Modèle Community (name, description, category, visibility, owner)
│   │   └── community_member.py     ← Modèle CommunityMember (role: owner|moderator|member, membership_status)
│   ├── serializers/
│   │   ├── community.py            ← Serializer création, liste, détail communauté
│   │   └── member.py               ← Serializer adhésion, rôle, exclusion
│   ├── services/
│   │   ├── community.py            ← Création communauté, rejoindre, quitter, modération
│   │   └── participant_sync.py     ← Synchronise CommunityMember.role avec ConversationParticipant.role
│   ├── views/
│   │   ├── community.py            ← Vues liste/découverte, détail, création, adhésion
│   │   └── member.py               ← Vues gestion membres (promotion, exclusion)
│   ├── tests/
│   │   ├── test_community.py       ← Tests création, adhésion publique/privée, modération
│   │   └── test_member_sync.py     ← Tests synchronisation rôle CommunityMember ↔ ConversationParticipant
│   ├── permissions.py              ← Permissions IsCommunityModerator, IsCommunityOwner
│   ├── admin.py                    ← Enregistrement Community et CommunityMember dans l'admin
│   ├── apps.py                     ← Configuration de l'app
│   ├── signals.py                  ← Signal post_save CommunityMember → sync ConversationParticipant
│   └── urls.py                     ← Routes /communities/, /communities/<id>/members/
│
├── moderation/                     ← Blocage utilisateur (cross-app)
│   ├── models/
│   │   └── blocked_user.py         ← Modèle BlockedUser (blocker, blocked, unicité de la paire)
│   ├── serializers/
│   │   └── blocked_user.py         ← Serializer bloquer / débloquer un utilisateur
│   ├── services/
│   │   └── blocking.py             ← Logique blocage : empêche messages, visibilité statuts, ajout en groupe
│   ├── views/
│   │   └── blocked_user.py         ← Vues liste contacts bloqués, bloquer, débloquer
│   ├── tests/
│   │   └── test_blocking.py        ← Tests : blocage effectif, aucun message reçu post-blocage
│   ├── admin.py                    ← Enregistrement BlockedUser dans l'admin
│   ├── apps.py                     ← Configuration de l'app
│   └── urls.py                     ← Routes /moderation/blocked/
│
├── static/                         ← Fichiers statiques servis directement au navigateur
│   ├── css/
│   │   ├── base.css                ← Variables CSS globales (couleurs, polices, espacements) — source de vérité
│   │   ├── components.css          ← Classes réutilisables : .btn, .bubble, .card, .avatar, .field
│   │   ├── chat.css                ← Styles spécifiques à l'interface de chat
│   │   ├── statuses.css            ← Styles spécifiques au feed et viewer de statuts
│   │   └── settings.css            ← Styles spécifiques aux pages de paramètres
│   ├── js/
│   │   ├── websocket.js            ← Connexion WebSocket, reconnexion automatique, resync messages
│   │   ├── chat.js                 ← Gestion UI chat : envoi message, indicateur frappe, scroll
│   │   └── utils.js                ← Fonctions utilitaires JS partagées (formatage date, etc.)
│   └── img/
│       └── .gitkeep                ← Dossier réservé aux images statiques (logo, icônes)
│
├── templates/                      ← Templates HTML Django (rendu côté serveur)
│   ├── base.html                   ← Template de base : <html>, <head>, navbar, messages flash, data-font, data-theme
│   ├── partials/
│   │   ├── navbar.html             ← Barre de navigation (liens, avatar utilisateur connecté)
│   │   ├── footer.html             ← Pied de page
│   │   └── flash_messages.html     ← Affichage des messages Django (success, error, warning)
│   ├── accounts/
│   │   ├── login.html              ← Page de connexion
│   │   ├── register.html           ← Page d'inscription
│   │   ├── password_reset.html     ← Page réinitialisation mot de passe
│   │   ├── profile.html            ← Page profil utilisateur (consultation)
│   │   └── settings.html           ← Page paramètres (notifications, confidentialité, police)
│   ├── chat/
│   │   ├── conversation_list.html  ← Liste des conversations (page d'accueil après connexion)
│   │   ├── conversation_detail.html← Interface de chat (bulles, input, indicateur frappe)
│   │   ├── group_form.html         ← Formulaire création / édition d'un groupe
│   │   └── group_members.html      ← Liste membres d'un groupe avec gestion des rôles
│   ├── statuses/
│   │   ├── status_feed.html        ← Bandeau horizontal des statuts des contacts
│   │   └── status_viewer.html      ← Visionneuse plein écran d'un statut
│   ├── communities/
│   │   ├── community_list.html     ← Page découverte des communautés (recherche, filtres)
│   │   ├── community_detail.html   ← Page d'une communauté (canal général + membres)
│   │   └── community_members.html  ← Liste membres avec gestion modération
│   └── moderation/
│       └── blocked_users.html      ← Liste des utilisateurs bloqués
│
├── tests/                          ← Tests globaux et utilitaires partagés entre apps
│   ├── factories/
│   │   ├── accounts.py             ← Factory User et UserSettings (factory_boy)
│   │   ├── chat.py                 ← Factory Conversation, Message, ConversationParticipant
│   │   ├── communities.py          ← Factory Community et CommunityMember
│   │   ├── moderation.py           ← Factory BlockedUser
│   │   └── statuses.py             ← Factory Status et StatusView
│   └── conftest.py                 ← Fixtures pytest globales (client authentifié, utilisateurs de test)
│
├── media/                          ← Fichiers uploadés par les utilisateurs (avatars, pièces jointes, statuts)
│   └── .gitkeep                    ← Garde le dossier dans Git (vide en dev, ignoré en prod)
│
└── docker/
    ├── Dockerfile                  ← Image Docker de l'application Django
    └── entrypoint.sh               ← Script de démarrage (migrations, collectstatic, lancement serveur)
```

---

## 6. Règle d'import entre apps

`core/` est la seule app importable par toutes les autres.
Les apps métier (`chat`, `accounts`, `statuses`, `communities`, `moderation`) **ne s'importent jamais entre elles directement**.
La communication inter-app passe par :
- les **signaux Django** (`post_save`, `post_delete`) — ex. création UserSettings après création User
- les **services explicites** appelés depuis une vue ou une tâche Celery
