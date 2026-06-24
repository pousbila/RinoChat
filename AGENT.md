# AGENT.md — Instructions universelles pour tout agent IA

> Ce fichier est la source de vérité pour tout agent IA travaillant sur RinoChat.
> Lis ce fichier EN PREMIER avant toute action sur le projet.
> Réfère-toi à PRD.md pour les fonctionnalités et SCHEMA.md pour la base de données.

---

## 1. C'est quoi ce projet ?

**RinoChat** est une application de messagerie instantanée type WhatsApp,
développée entièrement en Django (backend + frontend via templates Django).
Pas de framework JS séparé (pas de React, pas de Vue).

---

## 2. Stack technique (ne jamais dévier de ça)

| Composant       | Technologie                        |
|-----------------|------------------------------------|
| Backend         | Django 5 + Django REST Framework   |
| Temps réel      | Django Channels 4 (WebSocket)      |
| Base de données | PostgreSQL 16                      |
| Cache / Broker  | Redis 7                            |
| Tâches async    | Celery 5                           |
| Frontend        | Django Templates + CSS Variables   |
| Tests           | pytest + pytest-django             |
| Déploiement     | Docker Compose (local) + Railway   |

---

## 3. Architecture du projet

Architecture hybride Django feature-based :
- Django est le chef d'orchestre (logique principale)
- Redis gère le cache et le broker WebSocket
- Celery gère les tâches asynchrones (expiration statuts, emails, etc.)
- Chaque domaine métier est une app Django séparée

### Structure des apps

```
config/        → settings (base/dev/prod/test), asgi, urls, celery, routing WebSocket
core/          → utilitaires, permissions, mixins, validators partagés
accounts/      → User, auth, profil, UserSettings (inclus font_family)
chat/          → Conversation, ConversationParticipant, Message, groupes, WebSocket consumers
statuses/      → Status éphémère 24h, StatusView
communities/   → Community, CommunityMember (entité distincte des groupes)
moderation/    → BlockedUser, règles de blocage cross-domaines
static/        → CSS (charte graphique), JS minimal (WebSocket client uniquement)
templates/     → Templates Django globaux + par app
tests/         → conftest.py global, factories partagées
```

### Règle importante : group vs community

- Un **groupe** n'est qu'une `Conversation` de type `group`
  → logique dans `chat/`
- Une **communauté** a ses propres tables (`Community`, `CommunityMember`)
  → logique dans `communities/`
- `Conversation.type` a 3 valeurs : `direct` | `group` | `community`

---

## 4. Règles de code — à respecter absolument

### Structure interne de chaque app

Chaque app suit TOUJOURS ce découpage (jamais tout dans un seul fichier) :

```
mon_app/
├── models/          → modèles Django (un fichier par modèle)
├── serializers/     → sérialiseurs DRF
├── views/           → vues (fines, sans logique métier)
├── services/        → logique métier (toujours ici, jamais dans les vues)
├── forms/           → formulaires Django (si applicable)
├── tasks.py         → tâches Celery
├── signals.py       → signaux Django
├── permissions.py   → permissions DRF ou Django
├── urls.py          → routes de l'app
└── tests/           → tests (un fichier par sous-domaine)
```

### Règles de développement

- **TDD obligatoire** : écrire les tests AVANT le code pour chaque feature
- **Couverture minimum** : 70% sur les apps `chat`, `accounts`, `statuses`
- **Vues fines** : aucune logique métier dans les vues → tout va dans `services/`
- **Jamais de couleur ou police en dur dans les templates ou CSS**
  → toujours utiliser les variables CSS de `static/css/base.css`
- **WebSocket uniquement pour** : chat live, indicateur de frappe, présence en ligne
  → tout le reste = Django classique (rechargement de page)
- **Migrations versionnées** : jamais de modification manuelle en base
- **Permissions objet** : un utilisateur n'accède qu'aux conversations dont il est membre

### Patterns interdits

- ❌ Logique métier dans les vues ou les serializers
- ❌ Couleur ou police codée en dur dans HTML/CSS
- ❌ WebSocket pour des features qui n'en ont pas besoin
- ❌ Modifier la base de données sans migration Django
- ❌ Stocker des données sensibles dans les logs

---

## 5. Charte graphique (résumé)

Détail complet dans `docs/CHARTE.md`.

| Élément              | Valeur (mode clair)     | Valeur (mode sombre)  |
|----------------------|-------------------------|-----------------------|
| Accent principal     | `#0E7C8C`               | `#3FD0E0`             |
| Fond primaire        | `#FFFFFF`               | `#0F1115`             |
| Fond secondaire      | `#F1EFE8`               | `#1A1D23`             |
| Bulle envoyée        | accent + texte blanc    | accent + texte sombre |
| Bulle reçue          | fond secondaire         | fond secondaire       |

### Polices disponibles (configurables par l'utilisateur dans Paramètres)

| Valeur `data-font` | Police          | Caractère         |
|--------------------|-----------------|-------------------|
| `inter`            | Inter           | Défaut, neutre    |
| `nunito`           | Nunito          | Doux, arrondi     |
| `mulish`           | Mulish          | Épuré, minimaliste|
| `source_sans`      | Source Sans 3   | Classique, pro    |

Le fichier `static/css/base.css` contient toutes les variables CSS.
Ne jamais répéter une valeur de couleur ou de police en dehors de ce fichier.

---

## 6. WebSocket — scope et format

### Scope autorisé (WebSocket uniquement)

- `/ws/chat/<conversation_id>/` → messages temps réel

### Format JSON des messages WebSocket

```json
{
  "type": "message.new",
  "payload": {
    "id": "uuid",
    "content": "texte du message",
    "sender_id": "uuid",
    "created_at": "ISO8601"
  },
  "timestamp": "ISO8601",
  "sender_id": "uuid"
}
```

### Types d'événements autorisés

```
message.new       → nouveau message dans la conversation
message.delivered → message livré au destinataire
message.read      → message lu par le destinataire
typing.start      → utilisateur en train d'écrire
typing.stop       → utilisateur a arrêté d'écrire
```

---

## 7. Workflow de développement par feature

Pour chaque nouvelle feature, toujours dans cet ordre :

```
1. Modèle Django + migration
2. Tests unitaires du modèle (TDD — écrire le test avant le code)
3. Service (logique métier)
4. Tests du service
5. Vue (fine, délègue au service)
6. Tests de la vue (intégration)
7. Template HTML (utilise les variables CSS de base.css)
8. Test manuel dans le navigateur
9. git commit
```

Ne passer à la feature suivante que lorsque la feature en cours
est complète de bout en bout, testée, et fonctionnelle visuellement.

---

## 8. Fichiers de référence

| Fichier          | Contenu                                      |
|------------------|----------------------------------------------|
| `PRD.md`         | Fonctionnalités V1, user stories, hors-scope |
| `SCHEMA.md`      | Schéma de base de données (Mermaid ERD)      |
| `docs/CHARTE.md` | Design system complet                        |
| `AGENT.md`       | Ce fichier — règles universelles agent       |

---

## 9. Ce qui est hors scope V1 (ne jamais implémenter sans accord explicite)

- Appels audio/vidéo
- Chiffrement bout en bout (E2E)
- Application mobile native
- Réactions emoji sur les messages
- Réponses/citations de messages
- Sous-canaux dans les communautés
- Stickers et GIFs
- Partage de localisation

La liste complète est dans `PRD.md` section 3.

---

## 10. Comment démarrer sur ce projet (nouvel agent)

```
1. Lire AGENT.md (ce fichier)
2. Lire PRD.md (fonctionnalités)
3. Lire SCHEMA.md (base de données)
4. Lire docs/CHARTE.md (design)
5. Identifier la feature en cours de développement
6. Suivre le workflow section 7 ci-dessus
```

*Ne jamais commencer à coder sans avoir lu ces 4 fichiers.*
