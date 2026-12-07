# PRD — RinoChat

**Version :** 2.0 (Document cadre global)  
**Produit :** Application de messagerie instantanée temps réel (web mobile-first & API-ready)  
**Stack :** Django 5, Django REST Framework, Django Channels 4, PostgreSQL 16, Redis 7, Celery 5

> **Découpage par version :**
> - Fonctionnalités **V1 livrées** : voir [v1_feature.md](v1_feature.md)
> - Fonctionnalités **V2 en cours / planifiées** : voir [v2_feature.md](v2_feature.md)
> - Modèle de données : voir [SCHEMA.md](SCHEMA.md)
> - Règles d'ingénierie & design : voir [AGENT.md](AGENT.md), [docs/CONVENTIONS.md](docs/CONVENTIONS.md), [docs/CHARTE.md](docs/CHARTE.md)

---

## 1. Vision & Contexte

### 1.1 Problème
Les utilisateurs ont besoin d'un canal de communication simple, rapide, fiable et respectueux de la vie privée pour échanger en temps réel — en conversation directe, en groupe privé ou au sein de communautés thématiques — **identifié par email** (sans exposer son numéro de téléphone) et sans le bruit algorithmique des réseaux sociaux classiques.

### 1.2 Solution
**RinoChat** est une plateforme de messagerie instantanée web (mobile-first) adossée à une API REST/WebSocket conçue pour accueillir à terme des clients mobiles natifs. Elle combine :
- la **messagerie instantanée 1-to-1 et de groupe** (texte, fichiers, présence, accusés de lecture) ;
- les **statuts éphémères 24h** visibles par les contacts ;
- les **communautés thématiques** découvrables et modérées ;
- un **contrôle fin du profil, de l'apparence, des notifications et de la confidentialité**.

### 1.3 Utilisateurs cibles

| Persona | Besoin principal |
|---------|------------------|
| **Utilisateur grand public** | Discuter avec famille et amis en temps réel, partager médias et statuts éphémères |
| **Organisateur de groupe** | Créer et administrer des groupes privés (membres, rôles, liens d'invitation) |
| **Membre & animateur de communauté** | Rejoindre ou modérer des espaces thématiques sans exposer son numéro de téléphone |
| **Utilisateur soucieux de sa vie privée** | Maîtriser qui peut le contacter, bloquer facilement, contrôler sa visibilité et ses données |

### 1.4 Principes produit
1. **Temps réel d'abord** — latence faible via WebSocket et resynchronisation fiable.
2. **Clarté & Contraste** — interface épurée mobile-first, palette cyan maîtrisée, zéro friction.
3. **Confidentialité par défaut** — accès strict aux seules ressources autorisées (anti-IDOR), blocage cross-domaines, zéro fuite de données.
4. **Architecture pérenne & API-ready** — logique métier isolée dans `services/`, double exposition Web + API REST/WebSocket pour préparer sereinement les évolutions mobiles.

---

## 2. Architecture & Contraintes techniques

### 2.1 Stack imposée

| Composant | Technologie | Rôle |
|-----------|-------------|------|
| Backend & UI Web | **Django 5** + **Django Templates** (Tailwind / DaisyUI) | Chef d'orchestre, SSR mobile-first, ORM, auth |
| API REST | **Django REST Framework** | Endpoints JSON pour le web dynamique et les futurs clients mobiles |
| Temps réel | **Django Channels 4** (Daphne ASGI) | WebSockets temps réel (chat, présence, signalisation) |
| Base de données | **PostgreSQL 16** | Données relationnelles, contraintes, full-text search |
| Cache / Broker | **Redis 7** | Channel layer WebSocket, cache applicatif, broker Celery |
| Tâches asynchrones | **Celery 5** + `django-celery-beat` | Expiration statuts, nettoyage comptes, traitements médias |
| Stockage fichiers | API `Storage` Django | Stockage local en dev, S3 / Cloudflare R2 en production |

### 2.2 Schéma d'architecture

```
┌─────────────┐     HTTPS       ┌──────────────────┐
│   Client    │◄───────────────►│  Django (ASGI)   │
│ (Web/Mobile)│                 │  ├─ HTTP / API   │
│             │     WSS         │  └─ WS (Channels)│
│             │◄───────────────►│                  │
└─────────────┘                 └────────┬─────────┘
                                         │
                  ┌──────────────────────┼──────────────────────┐
                  ▼                      ▼                      ▼
           ┌────────────┐         ┌────────────┐         ┌────────────┐
           │ PostgreSQL │         │   Redis    │         │   Celery   │
           │ (données)  │         │  (cache +  │         │  workers   │
           │            │         │  channels) │         │  & beat    │
           └────────────┘         └────────────┘         └────────────┘
```

### 2.3 Découpage applicatif
- `config/` : settings multi-environnements (`base`, `development`, `production`, `test`), ASGI, URLs, Celery, routage WS.
- `core/` : énumérations, exceptions métier centralisées, validateurs MIME/UUID, pagination curseur, middlewares, `/health/`.
- `accounts/` : `User`, authentification OTP, profil, `UserSettings`, suppression de compte.
- `chat/` : `Conversation` (`direct` | `group` | `community`), `ConversationParticipant`, `Message`, recherche, WebSocket `ChatConsumer`.
- `statuses/` : `Status` 24h, `StatusView`, `StatusExclusion`, tâches Celery d'expiration et d'anonymisation.
- `communities/` : `Community`, `CommunityMember`, synchronisation du canal général.
- `moderation/` : `BlockedUser` et règles de blocage cross-domaines.

---

## 3. Exigences transverses (Sécurité, Performance, Qualité)

- **Sécurité** : CSRF actif sur toute mutation HTTP, `IsAuthenticated` par défaut sur l'API, filtrage anti-IDOR dès le QuerySet, authentification + vérification d'appartenance à la connexion WebSocket, cryptographie via `secrets`/`hmac`, validation taille + MIME réel par magic bytes + renommage UUID sur tout upload, rate limiting sur auth/uploads, zéro secret ou PII dans les logs.
- **Performance & Scalabilité** : pagination curseur sur les flux volumineux (50 messages/page), indexation explicite, `select_related`/`prefetch_related`, `transaction.atomic()` + `transaction.on_commit()` avant tout dispatch async/WS, application 100 % stateless.
- **Performance cible** : latence message WebSocket p95 < 300 ms, temps de réponse API p95 < 500 ms, disponibilité cible 99 %.
- **Qualité** : TDD systématique, couverture ≥ 70 % sur les apps cœur (`accounts`, `chat`, `statuses`), migrations versionnées sans modification manuelle en base.

---

## 4. Glossaire

| Terme | Définition |
|-------|------------|
| **Contact** | Utilisateur avec lequel une relation de messagerie existe (conversation directe ou groupe commun actif) |
| **Conversation directe** | Échange 1-to-1 privé entre deux utilisateurs identifiés par email |
| **Groupe** | Conversation privée multi-participants (≤ 256) sur invitation ou lien temporaire |
| **Communauté** | Espace thématique large (≤ 5 000), public ou privé, relié à son canal de discussion |
| **Statut** | Publication éphémère (24 h) visible par les contacts autorisés |
| **Sourdine** | Désactivation temporaire ou permanente des notifications d'une conversation |
