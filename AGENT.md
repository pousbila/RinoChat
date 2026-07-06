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

## 7. Workflow autonome de développement par feature

> **Règle absolue** : dès qu'une feature est demandée, l'agent l'exécute
> de bout en bout de manière **entièrement autonome**, sans demander
> de validation intermédiaire, jusqu'à la présentation finale.
> L'agent ne s'arrête PAS entre les étapes.

### Étapes obligatoires dans l'ordre strict

#### ÉTAPE 1 — Branche Git
```
git checkout -b feat/nom-de-la-feature
```
Créer une branche dédiée avant tout code. Nommage : `feat/`, `fix/`, `chore/`.

#### ÉTAPE 2 — Modèle + Migration (si nouveau modèle)
- Créer ou mettre à jour le modèle dans `app/models/nom_modele.py`
- Exporter depuis `app/models/__init__.py`
- Générer la migration : `python manage.py makemigrations`
- Ne jamais modifier la base manuellement

#### ÉTAPE 3 — 🔴 TDD RED : tests du service
- Écrire les tests unitaires dans `app/tests/test_services.py` **avant** le service
- Vérifier que les tests échouent (ImportError ou AssertionError attendu)
- Lancer : `pytest app/tests/test_services.py -v`
- Documenter chaque test en français : intention, cas testé, pourquoi

#### ÉTAPE 4 — 🟢 TDD GREEN : service métier
- Implémenter la logique dans `app/services/nom_service.py`
- Règle : **zéro logique métier** dans les vues ou serializers
- Lancer les tests jusqu'à 100 % de passage
- Documenter chaque fonction en français : paramètres, retour, effets de bord

#### ÉTAPE 5 — Serializer
- Créer dans `app/serializers/nom_serializer.py`
- Validation de format uniquement (pas de logique métier)
- Documenter les champs et les contraintes

#### ÉTAPE 6 — Vue API
- Créer dans `app/views/nom_view.py` — vue **fine** : reçoit, délègue au service, répond
- Brancher dans `app/urls.py`
- Inclure dans `config/urls.py` si nouveau préfixe
- Documenter la route, les codes HTTP retournés

#### ÉTAPE 7 — Template HTML (si vue HTML)
- Créer dans `templates/app/nom_template.html`
- Hériter de `base.html`
- Utiliser **uniquement** les variables CSS de `static/css/base.css`
- Jamais de couleur ou police en dur

#### ÉTAPE 8 — Tests d'intégration de la vue
- Écrire dans `app/tests/test_views.py`
- Tester les codes HTTP, les réponses, les cas d'erreur
- Lancer : `pytest app/tests/ -v`
- Couverture cible : ≥ 70 % sur `chat`, `accounts`, `statuses`

#### ÉTAPE 9 — Présentation finale et attente de validation

Avant tout commit, l'agent **s'arrête** et présente un résumé complet :

```
✅ Feature : nom de la feature
📁 Fichiers créés/modifiés : liste
🧪 Tests : X passent / X total
🌿 Branche : feat/nom-de-la-feature
📋 Prochaine feature suggérée : ...
```

L'agent attend le **feu vert explicite** de l'utilisateur avant de committer.

#### ÉTAPE 10 — Commit Git (uniquement après validation)

Une fois l'accord reçu, l'agent exécute :
```
git add .
git commit -m "feat(app): description courte de la feature"
```
Format de commit conventionnel : `feat`, `fix`, `chore`, `docs`, `test`.
Le message de commit est proposé par l'agent dans la présentation finale.

### Règles d'exécution autonome

- L'agent **ne demande pas de validation** entre les étapes 1 et 8
- L'agent **s'arrête obligatoirement** après l'étape 8 pour présentation
- L'agent **ne committe jamais** sans accord explicite de l'utilisateur
- L'agent **relit AGENT.md** au début de chaque feature
- Si un fichier existe déjà, l'agent le lit avant de le modifier
- Si un test échoue après GREEN, l'agent corrige avant de continuer
- L'agent **ne passe jamais** à la feature suivante sans que tous les tests passent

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
6. Lire aussi les dockers files dans docker/ pour comprendre la configuration docker : C'est toujours utilisé celà au lieu du Venv 
7. Exécuter le workflow autonome section 7 de bout en bout
```

*Ne jamais commencer à coder sans avoir lu ces 4 fichiers.*
*Ne jamais s'arrêter en milieu de feature — exécuter toutes les étapes jusqu'au commit.*
