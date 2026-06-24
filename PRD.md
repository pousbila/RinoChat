# PRD — RinoChat

**Version :** 1.0  
**Date :** 19 juin 2026  
**Statut :** Draft  
**Produit :** Application de messagerie instantanée (type WhatsApp)  
**Stack :** Django 5, Django Channels, PostgreSQL, Redis, Celery

---

## 1. Vision

### 1.1 Problème

Les utilisateurs ont besoin d’un canal de communication simple, fiable et privé pour échanger en temps réel avec leurs contacts — en conversation directe, en groupe ou au sein de communautés thématiques — sans la complexité des réseaux sociaux classiques.

### 1.2 Solution

**RinoChat** est une application de messagerie web (et mobile-ready) qui permet :

- de discuter en **1-to-1** et en **groupe** ;
- de partager du **texte et des fichiers** ;
- de publier des **statuts éphémères** (24 h), visibles par ses contacts ;
- de rejoindre des **communautés** autour d’intérêts communs ;
- de contrôler son **profil, ses notifications et sa confidentialité**.

L’expérience cible est familière (proche de WhatsApp) : conversations en temps réel, indicateurs de présence et de lecture, interface épurée, latence faible.

### 1.3 Utilisateurs cibles

| Persona | Besoin principal |
|---------|------------------|
| **Utilisateur grand public** | Discuter avec famille et amis, partager photos/vidéos, voir les statuts des proches |
| **Organisateur de groupe** | Créer et administrer des groupes (ajout/retrait de membres, règles basiques) |
| **Membre de communauté** | Rejoindre des espaces thématiques, y participer sans exposer son numéro de téléphone |
| **Utilisateur soucieux de la vie privée** | Maîtriser qui peut le contacter, qui voit son statut en ligne et ses informations |

### 1.4 Principes produit

1. **Temps réel d’abord** — Les messages doivent apparaître instantanément via WebSocket.
2. **Simplicité** — Chaque écran a un objectif clair ; pas de fonctionnalités cachées en V1.
3. **Confidentialité par défaut** — Paramètres explicites, pas de partage de données hors du produit.
4. **Éphémère par design** — Les statuts expirent automatiquement ; pas d’archivage public.
5. **Évolutivité** — Architecture prête pour V2 (appels, chiffrement E2E, etc.) sans refonte majeure.

### 1.5 Objectifs business (V1)

- Livrer un MVP fonctionnel et stable utilisable par un cercle restreint de bêta-testeurs.
- Valider l’adoption des statuts éphémères et des communautés comme différenciateurs.
- Poser des fondations techniques solides (WebSocket, files async, stockage fichiers) pour la montée en charge.

---

## 2. Fonctionnalités V1

### 2.1 Authentification (email + mot de passe)

#### Description

Inscription, connexion, déconnexion et réinitialisation de mot de passe via **email** et **mot de passe**. Pas de connexion sociale ni OTP en V1.

#### User stories

| ID | En tant que… | Je veux… | Afin de… |
|----|--------------|----------|----------|
| AUTH-01 | Visiteur | créer un compte avec email et mot de passe | accéder à RinoChat |
| AUTH-02 | Utilisateur | me connecter avec mes identifiants | retrouver mes conversations |
| AUTH-03 | Utilisateur | me déconnecter | sécuriser mon compte sur un appareil partagé |
| AUTH-04 | Utilisateur | réinitialiser mon mot de passe par email | récupérer l’accès si je l’oublie |
| AUTH-05 | Utilisateur | voir un message d’erreur clair en cas d’échec | comprendre ce qui ne va pas |

#### Spécifications fonctionnelles

- **Inscription**
  - Champs obligatoires : email (unique, format valide), mot de passe, nom d’affichage.
  - Mot de passe : minimum 8 caractères, au moins une majuscule, une minuscule et un chiffre.
  - Email de confirmation envoyé à l’inscription (compte actif après validation du lien).
  - Rate limiting sur les tentatives d’inscription (anti-spam).

- **Connexion**
  - Session persistante via cookie sécurisé (`HttpOnly`, `Secure`, `SameSite=Lax`).
  - Verrouillage temporaire après 5 tentatives échouées (15 min).
  - Redirection vers la liste des conversations après connexion réussie.

- **Réinitialisation mot de passe**
  - Lien à usage unique, expiration 1 h.
  - Notification par email à chaque changement de mot de passe.

#### Critères d’acceptation

- [ ] Un utilisateur peut s’inscrire, valider son email et se connecter.
- [ ] Les sessions expirent après 30 jours d’inactivité.
- [ ] Les mots de passe sont hashés (Django `PBKDF2` ou `Argon2`).
- [ ] Aucune information sensible n’apparaît dans les logs.

---

### 2.2 Messages texte et fichiers (1-to-1)

#### Description

Conversations privées entre deux utilisateurs. Envoi de messages texte et de pièces jointes (images, documents, audio). Livraison et affichage en temps réel via WebSocket.

#### User stories

| ID | En tant que… | Je veux… | Afin de… |
|----|--------------|----------|----------|
| MSG-01 | Utilisateur | démarrer une conversation avec un contact | échanger en privé |
| MSG-02 | Utilisateur | envoyer un message texte | communiquer instantanément |
| MSG-03 | Utilisateur | envoyer un fichier (image, PDF, audio) | partager du contenu riche |
| MSG-04 | Utilisateur | voir quand mon message est livré et lu | savoir si mon interlocuteur l’a vu |
| MSG-05 | Utilisateur | voir l’historique de la conversation | retrouver d’anciens échanges |
| MSG-06 | Utilisateur | rechercher dans mes conversations | retrouver un message rapidement |

#### Spécifications fonctionnelles

- **Types de messages**
  - Texte (max 4 096 caractères).
  - Fichiers : images (JPEG, PNG, WebP, GIF), documents (PDF, DOCX, TXT), audio (MP3, OGG, M4A).
  - Taille max par fichier : **25 Mo**.
  - Prévisualisation inline pour images ; icône + nom de fichier pour documents.

- **Temps réel (Django Channels)**
  - WebSocket dédié au canal de chat (`/ws/chat/`).
  - Événements : `message.new`, `message.delivered`, `message.read`, `typing.start`, `typing.stop`.
  - Reconnexion automatique côté client avec resynchronisation des messages manqués (depuis le dernier `message_id` connu).

- **Accusés de réception**
  - **Envoyé** : message persisté en base.
  - **Livré** : reçu par le client du destinataire (WebSocket actif ou polling de secours).
  - **Lu** : conversation ouverte par le destinataire.

- **Historique**
  - Pagination par curseur (`before_id` / `after_id`), 50 messages par page.
  - Conservation illimitée en V1 (pas de suppression automatique).

- **Recherche**
  - Recherche full-text sur le contenu des messages de l’utilisateur (PostgreSQL `tsvector`).
  - Résultats groupés par conversation, surlignage du terme recherché.

#### Modèle de données (aperçu)

```
Conversation (type: direct)
  └── participants: [User, User]
  └── messages[]
        ├── content (texte nullable)
        ├── attachment (FileField nullable)
        ├── status: sent | delivered | read
        └── created_at
```

#### Critères d’acceptation

- [ ] Deux utilisateurs peuvent échanger des messages texte en < 500 ms (réseau local).
- [ ] Un fichier de 10 Mo est uploadé et visible par le destinataire.
- [ ] Les indicateurs livré/lu se mettent à jour en temps réel.
- [ ] L’historique est consultable après rechargement de la page.
- [ ] La recherche retourne des résultats pertinents en < 1 s.

---

### 2.3 Statuts éphémères (24 h)

#### Description

Publication de statuts (texte, image ou vidéo courte) visibles par les contacts pendant **24 heures**, puis supprimés automatiquement. Expérience proche des « stories » WhatsApp/Instagram.

#### User stories

| ID | En tant que… | Je veux… | Afin de… |
|----|--------------|----------|----------|
| STA-01 | Utilisateur | publier un statut (texte, image ou vidéo) | partager un moment éphémère |
| STA-02 | Utilisateur | voir les statuts de mes contacts | suivre ce qu’ils partagent |
| STA-03 | Utilisateur | savoir qui a vu mon statut | mesurer l’engagement |
| STA-04 | Utilisateur | que mon statut disparaisse après 24 h | ne pas laisser de contenu pérenne |
| STA-05 | Utilisateur | masquer les statuts d’un contact | contrôler ce que je vois |

#### Spécifications fonctionnelles

- **Types de statuts**
  - Texte (max 700 caractères) sur fond coloré personnalisable.
  - Image (JPEG, PNG, WebP) — max 10 Mo.
  - Vidéo (MP4, WebM) — max 30 s, max 50 Mo.

- **Visibilité**
  - Par défaut : tous les contacts (utilisateurs avec lesquels une conversation directe existe ou qui sont dans un groupe commun).
  - Exclusion possible par contact (liste noire statuts).

- **Expiration**
  - `expires_at = created_at + 24 h`.
  - Tâche Celery planifiée : suppression du statut et des fichiers associés toutes les heures.
  - Les vues (`StatusView`) sont conservées 7 jours à des fins statistiques internes, puis anonymisées.

- **Affichage**
  - Bandeau horizontal en haut de l’écran d’accueil : avatars des contacts ayant un statut non vu (anneau coloré).
  - Lecture en plein écran, navigation tap gauche/droite entre statuts d’un même utilisateur puis utilisateur suivant.
  - Compteur de vues visible uniquement par l’auteur du statut.

- **Temps réel**
  - Notification WebSocket `status.new` aux contacts éligibles.
  - Pas de WebSocket dédié aux statuts : le bandeau se rafraîchit au chargement et via notification push in-app.

#### Critères d’acceptation

- [ ] Un statut publié est visible par les contacts dans les 24 h suivantes.
- [ ] Après 24 h, le statut n’est plus accessible (fichier supprimé du stockage).
- [ ] L’auteur voit la liste des viewers en temps quasi réel.
- [ ] Un contact masqué n’apparaît plus dans le bandeau de statuts.

---

### 2.4 Groupes et communautés

#### Description

Deux types de conversations collectives :

- **Groupe** — espace privé, sur invitation, taille limitée (famille, amis, équipe).
- **Communauté** — espace plus large, thématique, avec découverte et adhésion ouverte ou sur demande.

#### User stories

| ID | En tant que… | Je veux… | Afin de… |
|----|--------------|----------|----------|
| GRP-01 | Utilisateur | créer un groupe et inviter des membres | discuter à plusieurs en privé |
| GRP-02 | Admin de groupe | ajouter/retirer des membres | gérer la composition |
| GRP-03 | Membre | envoyer des messages texte et fichiers dans un groupe | partager avec tous |
| GRP-04 | Utilisateur | créer ou rejoindre une communauté | participer à un espace thématique |
| GRP-05 | Admin communauté | modérer les membres (exclure, rôle) | maintenir un espace sain |
| GRP-06 | Utilisateur | quitter un groupe ou une communauté | contrôler mes participations |

#### Spécifications fonctionnelles

##### Groupes

| Attribut | Valeur V1 |
|----------|-----------|
| Taille max | 256 membres |
| Visibilité | Privé (sur invitation uniquement) |
| Rôles | `admin`, `membre` |
| Photo de groupe | Oui (optionnelle) |
| Nom de groupe | Oui (obligatoire) |

- Création : tout utilisateur authentifié.
- Invitation : par lien unique (expiration 7 jours) ou ajout direct par un admin (si le contact a une conversation directe avec l’admin).
- Messages : mêmes types et limites que le 1-to-1.
- Notifications : tous les membres reçoivent les messages (sauf si conversation en sourdine).

##### Communautés

| Attribut | Valeur V1 |
|----------|-----------|
| Taille max | 5 000 membres |
| Visibilité | Publique (liste consultable) ou privée (sur demande) |
| Rôles | `propriétaire`, `modérateur`, `membre` |
| Description | Oui (obligatoire, max 500 caractères) |
| Catégories | Liste prédéfinie (Tech, Sport, Musique, Autre…) |

- Découverte : page « Communautés » avec recherche par nom et filtre par catégorie.
- Adhésion publique : instantanée. Adhésion privée : demande validée par un modérateur.
- Messages : canal unique « général » en V1 (pas de sous-canaux).
- Modération : exclusion de membre, promotion/rétrogradation de rôle.

##### Fonctionnalités communes

- Liste des membres avec statut en ligne.
- Indicateur « X personnes tapent… » (max 3 noms affichés).
- Épinglage d’un message par admin/modérateur (1 seul épinglé à la fois).
- Historique et recherche identiques au 1-to-1.

#### Critères d’acceptation

- [ ] Un groupe de 10 membres échange des messages en temps réel.
- [ ] Un admin peut retirer un membre ; celui-ci ne voit plus les nouveaux messages.
- [ ] Une communauté publique est rejoignable depuis la page de découverte.
- [ ] Une communauté privée requiert l’approbation d’un modérateur.
- [ ] Les rôles et permissions sont respectés (seul admin/modérateur peut épingler).

---

### 2.5 Paramètres (profil, notifications, confidentialité)

#### Description

Espace centralisé pour gérer l’identité, les préférences de notification et les options de confidentialité.

#### User stories

| ID | En tant que… | Je veux… | Afin de… |
|----|--------------|----------|----------|
| SET-01 | Utilisateur | modifier mon nom, photo et statut personnel | personnaliser mon profil |
| SET-02 | Utilisateur | configurer mes notifications | ne pas être dérangé inutilement |
| SET-03 | Utilisateur | contrôler qui voit mes infos | protéger ma vie privée |
| SET-04 | Utilisateur | bloquer un utilisateur | ne plus recevoir ses messages |
| SET-05 | Utilisateur | supprimer mon compte | exercer mon droit à l’effacement |

#### Spécifications fonctionnelles

##### Profil

| Champ | Contrainte |
|-------|------------|
| Nom d’affichage | 2–50 caractères, modifiable |
| Photo de profil | JPEG/PNG, max 5 Mo, recadrage carré |
| Bio / statut personnel | Max 139 caractères (affiché sous le nom) |
| Email | Affiché, non modifiable en V1 |

##### Notifications

| Paramètre | Options | Défaut |
|-----------|---------|--------|
| Messages 1-to-1 | Tout / Mentions seulement / Rien | Tout |
| Messages de groupe | Tout / Mentions seulement / Rien | Tout |
| Messages communauté | Tout / Rien | Tout |
| Nouveaux statuts contacts | Oui / Non | Oui |
| Son | Oui / Non | Oui |
| Notifications bureau (Web Push) | Oui / Non | Non |

- Sourdine par conversation : durées 8 h / 1 semaine / toujours.
- Notifications délivrées via WebSocket in-app ; Web Push optionnel (service worker).

##### Confidentialité

| Paramètre | Options | Défaut |
|-----------|---------|--------|
| Dernière connexion | Tout le monde / Mes contacts / Personne | Mes contacts |
| Statut en ligne | Tout le monde / Mes contacts / Personne | Mes contacts |
| Photo de profil | Tout le monde / Mes contacts / Personne | Tout le monde |
| Qui peut m’ajouter à un groupe | Tout le monde / Mes contacts | Mes contacts |
| Visibilité de mes statuts éphémères | Contacts / Contacts sauf… / Personne | Contacts |

##### Blocage et sécurité

- **Bloquer un utilisateur** : plus de messages entrants, plus de visibilité mutuelle des statuts, plus d’ajout en groupe.
- **Liste de contacts bloqués** : consultable et déblocable depuis les paramètres.
- **Suppression de compte** : confirmation par mot de passe ; suppression des données personnelles sous 30 jours (Celery) ; anonymisation des messages dans les groupes/communautés (« Utilisateur supprimé »).

#### Critères d’acceptation

- [ ] Les modifications de profil sont visibles par les contacts immédiatement.
- [ ] La sourdine empêche les notifications sans masquer la conversation.
- [ ] Un utilisateur bloqué ne peut plus envoyer de messages.
- [ ] La suppression de compte rend le profil inaccessible et planifie l’effacement des données.

---

## 3. Hors scope V1

Les éléments suivants sont **explicitement exclus** de la V1. Ils pourront être adressés en V2+.

### 3.1 Fonctionnalités produit

| Fonctionnalité | Raison de l’exclusion |
|----------------|----------------------|
| Appels audio / vidéo | Complexité technique élevée (WebRTC, TURN/STUN) |
| Chiffrement de bout en bout (E2E) | Nécessite gestion de clés, récupération, audit crypto |
| Connexion via téléphone / OTP SMS | Coût opérateur, conformité, dépendance tierce |
| Connexion sociale (Google, Apple) | OAuth multi-provider, maintenance |
| Messages vocaux enregistrés in-app | UX dédiée, stockage audio, waveform |
| Réactions emoji sur messages | Nice-to-have, pas bloquant pour le MVP |
| Réponses / citations de messages | Reporté pour simplifier le modèle de messages |
| Transfert de messages | Dépend des citations |
| Messages éphémères (disparaissent après lecture) | Différent des statuts 24 h |
| Sous-canaux dans les communautés | Complexité modération et navigation |
| Stickers et GIFs intégrés | Dépendance API tierce (Giphy, etc.) |
| Partage de localisation en temps réel | Vie privée, permissions navigateur |
| Multi-appareils synchronisés (tablette + desktop + mobile) | V1 = web responsive, pas d’apps natives |
| Traduction automatique des messages | API ML tierce |
| Sauvegarde / export de conversations | Conformité RGPD reportée post-MVP |
| Thèmes personnalisés / mode sombre | Cosmétique, non critique |
| Bots et intégrations (webhooks, API publique) | Plateforme, pas messagerie core |

### 3.2 Technique

| Élément | Reporté à |
|---------|-----------|
| Application mobile native (iOS/Android) | V2 |
| CDN dédié pour les médias | V2 (V1 : stockage local/S3 simple) |
| Sharding PostgreSQL | V2 (V1 : instance unique) |
| Monitoring avancé (Datadog, Sentry) | V1.1 |
| CI/CD complet avec déploiement blue-green | V1.1 |
| Tests de charge automatisés | V1.1 |

---

## 4. Contraintes techniques

### 4.1 Stack imposée

| Composant | Technologie | Rôle |
|-----------|-------------|------|
| Backend | **Django 5** | Logique métier, ORM, auth, API REST |
| Temps réel | **Django Channels 4** | WebSocket pour le chat uniquement |
| Base de données | **PostgreSQL 16** | Données relationnelles, full-text search |
| Cache / broker | **Redis 7** | Channel layer, cache sessions, broker Celery |
| Tâches async | **Celery 5** | Expiration statuts, emails, nettoyage comptes |
| Fichiers | Django `FileField` + stockage configurable | Médias (local dev, S3 prod) |

### 4.2 Architecture

```
┌─────────────┐     HTTPS       ┌──────────────────┐
│   Client    │◄───────────────►│  Django (ASGI)   │
│  (Browser)  │                 │  ├─ HTTP (views) │
│             │     WSS         │  └─ WS (Channels)│
│             │◄───────────────►│                  │
└─────────────┘                 └────────┬─────────┘
                                           │
                    ┌──────────────────────┼──────────────────────┐
                    ▼                      ▼                      ▼
             ┌────────────┐        ┌────────────┐        ┌────────────┐
             │ PostgreSQL │        │   Redis    │        │   Celery   │
             │            │        │  (cache +  │        │  workers   │
             │            │        │  channels) │        │            │
             └────────────┘        └────────────┘        └────────────┘
```

### 4.3 Django — structure applicative

```
rinchat/
├── config/              # settings, asgi, urls, celery
├── accounts/            # User, auth, profil
├── chat/                # conversations, messages, WebSocket consumers
├── statuses/            # statuts éphémères 24 h
├── groups/              # groupes et communautés
├── notifications/       # préférences, push in-app
└── core/                # utilitaires, permissions, mixins
```

### 4.4 WebSocket (Django Channels)

- **Scope V1** : chat uniquement (`/ws/chat/<conversation_id>/`).
- **Pas de WebSocket** pour : statuts, notifications système, présence globale (polling léger ou événements via le canal chat actif).
- **Authentification WS** : token de session Django validé à la connexion ; rejet si session expirée.
- **Channel layer** : Redis (`channels_redis`).
- **Groupes Channels** : un groupe par `conversation_id` pour le broadcast des messages.
- **Format des messages** : JSON structuré avec `type`, `payload`, `timestamp`, `sender_id`.

### 4.5 API REST (complément HTTP)

Endpoints REST pour les opérations non temps réel :

| Domaine | Exemples d’endpoints |
|---------|---------------------|
| Auth | `POST /api/auth/register/`, `POST /api/auth/login/` |
| Conversations | `GET /api/conversations/`, `POST /api/conversations/` |
| Messages | `GET /api/conversations/<id>/messages/`, `POST /api/conversations/<id>/messages/` |
| Statuts | `GET /api/statuses/`, `POST /api/statuses/`, `POST /api/statuses/<id>/view/` |
| Groupes | `GET /api/groups/`, `POST /api/groups/<id>/members/` |
| Communautés | `GET /api/communities/`, `POST /api/communities/<id>/join/` |
| Paramètres | `PATCH /api/settings/profile/`, `PATCH /api/settings/privacy/` |

- Sérialisation : Django REST Framework.
- Pagination : curseur pour messages, offset pour listes.
- Upload fichiers : `multipart/form-data`, validation MIME côté serveur.

### 4.6 Base de données

- Index sur `(conversation_id, created_at)` pour les messages.
- Index sur `(user_id, expires_at)` pour les statuts actifs.
- Contrainte d’unicité : un seul conversation directe par paire d’utilisateurs.
- Full-text search : champ `search_vector` sur `Message.content` (trigger PostgreSQL).
- Migrations Django versionnées, pas de modification manuelle en prod.

### 4.7 Celery — tâches planifiées

| Tâche | Fréquence | Action |
|-------|-----------|--------|
| `expire_statuses` | Toutes les heures | Supprime statuts et fichiers expirés |
| `cleanup_status_views` | Quotidien | Anonymise les vues > 7 jours |
| `process_account_deletion` | Quotidien | Finalise les suppressions de compte |
| `send_digest_emails` | — | Hors scope V1 |

### 4.8 Sécurité

- HTTPS obligatoire en production.
- CSRF sur toutes les requêtes HTTP mutantes.
- Validation stricte des types MIME (python-magic ou whitelist).
- Scan antivirus des fichiers uploadés : hors scope V1, prévoir le hook.
- Rate limiting : `django-ratelimit` sur auth et upload.
- Permissions objet : un utilisateur ne accède qu’aux conversations dont il est membre.
- Logs d’audit sur actions sensibles (blocage, suppression compte, promotion rôle).

### 4.9 Performance cible

| Métrique | Objectif V1 |
|----------|-------------|
| Latence message (p95) | < 300 ms (WebSocket, même région) |
| Temps de chargement page conversations | < 2 s (3G) |
| Utilisateurs concurrents WebSocket | 500 (single instance) |
| Disponibilité | 99 % (hors maintenance planifiée) |

### 4.10 Environnements

| Env | Usage |
|-----|-------|
| `development` | SQLite optionnel pour tests unitaires ; PostgreSQL en local |
| `staging` | Miroir prod, données anonymisées |
| `production` | PostgreSQL managé, Redis managé, S3 pour médias |

---

## 5. Critères de succès

### 5.1 Critères fonctionnels (go/no-go V1)

| # | Critère | Mesure |
|---|---------|--------|
| F1 | Inscription → validation email → première conversation en < 5 min | Test utilisateur (n=5) |
| F2 | Message texte 1-to-1 délivré en temps réel | 100 % des tests E2E passent |
| F3 | Upload et affichage d’une image 5 Mo en 1-to-1 | 100 % des tests E2E passent |
| F4 | Statut visible 24 h puis inaccessible | Test automatisé Celery |
| F5 | Groupe de 20 membres fonctionnel (messages + rôles) | Test manuel + auto |
| F6 | Communauté publique rejoignable et messagerie active | Test manuel |
| F7 | Blocage effectif (0 message reçu post-blocage) | Test automatisé |
| F8 | Suppression de compte planifiée et exécutée | Test automatisé Celery |

### 5.2 Critères techniques

| # | Critère | Mesure |
|---|---------|--------|
| T1 | WebSocket stable sur 1 h de connexion continue | 0 déconnexion non volontaire |
| T2 | Reconnexion WS + resync messages | Test automatisé |
| T3 | Couverture tests unitaires backend | ≥ 70 % sur `chat`, `accounts`, `statuses` |
| T4 | Aucune vulnérabilité critique (OWASP top 10) | Audit manuel pré-lancement |
| T5 | Migrations applicables sur base vide et existante | CI vert |

### 5.3 Critères d’expérience utilisateur

| # | Critère | Mesure |
|---|---------|--------|
| U1 | SUS (System Usability Scale) | Score ≥ 70 |
| U2 | Taux de complétion onboarding (inscription → 1er message) | ≥ 80 % |
| U3 | Temps moyen pour envoyer un premier message | < 3 min après inscription |
| U4 | Accessibilité clavier sur les écrans principaux | Navigation complète sans souris |

### 5.4 Critères d’adoption (bêta, 30 jours post-lancement)

| # | Critère | Objectif |
|---|---------|----------|
| A1 | Utilisateurs actifs hebdomadaires (WAU) | ≥ 50 |
| A2 | Rétention J7 | ≥ 40 % |
| A3 | Messages envoyés / utilisateur / jour (médiane) | ≥ 5 |
| A4 | Statuts publiés / utilisateur / semaine (médiane) | ≥ 1 |
| A5 | Taux de création de groupes | ≥ 20 % des utilisateurs |

### 5.5 Critères de non-régression (qualité)

- Zéro perte de message confirmée en production pendant la bêta.
- Zéro fuite de données entre conversations (tests de permissions).
- Temps de réponse API p95 < 500 ms sous charge nominale (100 req/s).

---

## Annexes

### A. Glossaire

| Terme | Définition |
|-------|------------|
| **Contact** | Utilisateur avec lequel une relation de messagerie existe (conversation directe ou groupe commun) |
| **Conversation directe** | Échange 1-to-1 entre deux utilisateurs |
| **Groupe** | Conversation privée multi-participants (≤ 256) |
| **Communauté** | Espace thématique large (≤ 5 000), public ou privé |
| **Statut** | Contenu éphémère (24 h) visible par les contacts |
| **Sourdine** | Désactivation temporaire ou permanente des notifications d’une conversation |

### B. Priorisation MoSCoW (V1)

| Must have | Should have | Could have | Won't have (V1) |
|-----------|-------------|------------|-----------------|
| Auth email/password | Recherche messages | Web Push | Appels audio/vidéo |
| Messages texte 1-to-1 | Indicateur « en train d’écrire » | Épinglage message groupe | E2E encryption |
| Fichiers 1-to-1 | Sourdine par conversation | | OTP / login social |
| WebSocket chat | Statuts vidéo | | |
| Statuts 24 h (texte + image) | | | |
| Groupes (basique) | | | |
| Communautés (basique) | | | |
| Profil + confidentialité | | | |
| Blocage utilisateur | | | |

### C. Prochaines étapes

1. Valider ce PRD avec les parties prenantes.
2. Rédiger les spécifications techniques détaillées (schéma ER, contrats WebSocket, maquettes).
3. Découper en sprints : Sprint 1 (auth + 1-to-1), Sprint 2 (groupes + WS), Sprint 3 (statuts + Celery), Sprint 4 (communautés + paramètres).
4. Mettre en place l’environnement de développement (Docker Compose : Django, PostgreSQL, Redis, Celery).

---

*Document maintenu par l’équipe produit RinoChat. Toute modification doit être versionnée dans le dépôt.*
