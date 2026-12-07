# Fonctionnalités V2 — RinoChat (Roadmap complète)

**Objectif V2 :** Porter **RinoChat** au niveau des grandes messageries de référence (**WhatsApp, Telegram, Signal, Discord**) tout en conservant son identité propre : rapide, épurée, respectueuse de la vie privée (identification par email / `@pseudo` sans exposer le numéro de téléphone) et prête pour les clients mobiles.

**Référence globale :** [PRD.md](PRD.md) · **Acquis V1 :** [v1_feature.md](v1_feature.md)

---

## Phase V2.0 — Polissage UX temps réel, Productivité & Confidentialité active

### 1. Confidentialité active & Présence fine
- **Application stricte de `UserSettings`** (`privacy_last_seen`, `privacy_online`, `privacy_avatar`) dans toutes les vues HTML, API et payloads WebSocket.
- **Horodatage de présence précis** : *« Vu aujourd'hui à HH:MM »* ou *« Vu hier à HH:MM »* quand hors ligne (si autorisé).
- **Présence Redis temps réel** : passage automatique `is_online=False` à la déconnexion WebSocket et expiration par TTL Redis.
- **Statut de disponibilité personnalisé** : *Disponible*, *Occupé*, *Ne pas déranger*, ou statut libre court (ex. *« En réunion »*).
- **Identifiant public `@pseudo` + QR Code de profil** : partager son contact par lien direct ou QR Code sans révéler son adresse email.
- **Langue de l'application (i18n)** : choix de la langue dans les paramètres (`Français` par défaut, `Anglais`, architecture prête pour d'autres langues), appliqué dynamiquement aux templates (`<html lang="...">`), aux emails (OTP, reset) et aux réponses API via `django.utils.translation` + `LocaleMiddleware`.

### 2. Confort temps réel & Notifications
- **Titre d'onglet dynamique** : `(3) RinoChat` mis à jour en direct via WebSocket.
- **Notifications sonores** discrètes à la réception d'un message (respecte `notify_sound` et la sourdine).
- **Notifications bureau (Web Push)** via Service Worker (respecte `notify_web_push`).
- **Prévisualisation média avant envoi** : miniature d'image, nom/taille du fichier et possibilité d'ajouter une légende ou d'annuler.
- **Frappe multi-utilisateurs** en groupe/communauté : *« Alice et Karim écrivent… »* (max 3 noms).
- **Raccourcis clavier productivité** : `Ctrl+K` (palette de recherche globale instantanée), `↑` (éditer son dernier message), `Échap` (fermer/revenir).

### 3. Organisation avancée des conversations
- **Dossiers / Onglets de chats personnalisés** : *Tous*, *Non lus*, *Favoris*, *Archivés* + dossiers créés par l'utilisateur (*Travail*, *Famille*…).
- **Épinglage de conversations** : jusqu'à 5 conversations prioritaires fixées en haut de la liste.
- **Archivage & « Marquer comme non lu »** : archiver une conversation sans la supprimer, ou la remettre en non lue manuellement.
- **Brouillons synchronisés** : conservation automatique du texte en cours de saisie si l'on change de conversation (*« Brouillon : … »*).
- **Espace « Messages enregistrés »** : conversation privée avec soi-même servant de bloc-notes / transfert de fichiers personnel.

---

## Phase V2.1 — Interactions riches, Vocaux & Statuts niveau WhatsApp

### 4. Interactions avancées sur les messages
- **Réactions emoji temps réel** (`MessageReaction`, événement WS `message.reaction`, compteur et liste des votants).
- **Répondre / Citer (`reply_to`)** : affichage du message cité dans la bulle + clic pour défiler vers l'original.
- **Transférer un message** vers une ou plusieurs conversations (mention *« Transféré »*).
- **Modifier un message** (fenêtre de 15 min, mention *« modifié »*, événement WS `message.edited`).
- **Supprimer un message** : *« Supprimer pour moi »* ou *« Supprimer pour tout le monde »* (événement WS `message.deleted`).
- **Messages favoris / étoilés** : épingler des messages importants dans un onglet centralisé.
- **Formatage riche léger** : gras, italique, barré, code inline et blocs de code avec coloration syntaxique.
- **Messages programmés & Envoi silencieux** : planifier l'envoi d'un message à une date/heure précise (Celery) ou envoyer sans alerte sonore.
- **Rappels sur message** : *« Me rappeler dans 1h / demain »* via notification Celery.

### 5. Messages vocaux, Médias éphémères & Sondages
- **Messages vocaux enregistrés in-app** : capture micro (`MediaRecorder` OGG/WebM/M4A), lecture intégrée avec waveform, pause/reprise et vitesse `1x / 1.5x / 2x`.
- **Médias « Vue unique » (View Once)** : photo ou vidéo consultable une seule fois puis détruite du stockage.
- **Messages éphémères par conversation** : auto-suppression configurable (24h, 7 jours, 90 jours) par conversation.
- **Sondages interactifs** dans les groupes et communautés (choix unique/multiple, anonyme ou public, résultats temps réel).
- **Galerie médias / liens / documents par conversation** : panneau latéral listant toutes les photos, PDF, audio et liens partagés dans le chat.
- **Filtres de recherche avancés** : filtrer par expéditeur, plage de dates ou type (*images*, *documents*, *vocaux*, *liens*).

### 6. Statuts 24h — Expérience complète
- **Répondre & réagir directement à un statut** (envoie un message privé citant le statut).
- **Statuts vidéo fluides** : barre de progression calée sur la durée réelle de la vidéo (≤ 30 s) + bouton mute/unmute.
- **Confidentialité granulaire par statut** : *« Mes contacts sauf… »* ou *« Partager uniquement avec… »*.
- **Suppression manuelle** d'un statut actif avant expiration des 24h.

---

## Phase V2.2 — Appels WebRTC, Communautés avancées & Médias riches

### 7. Appels Audio, Vidéo & Salons vocaux (WebRTC)
- **Activation de l'onglet Appels** dans la sidebar (historique des appels entrants, sortants et manqués).
- **Appels 1-to-1 audio & vidéo** via WebRTC + signalisation Django Channels (`/ws/call/<conversation_id>/`) + serveurs STUN/TURN.
- **Appels de groupe** (jusqu'à 8–16 participants) + **partage d'écran** en appel.
- **Salons vocaux (« Huddles »)** dans les communautés pour discuter en direct sans lancer un appel formel.

### 8. Communautés & Groupes de grande taille
- **Sous-canaux thématiques** dans les communautés (`#annonces` en lecture seule, `#général`, `#entraide`, etc.).
- **Mentions `@utilisateur`** avec autocomplétion et notification prioritaire (`notify_group=mentions`).
- **Mode lent (Slow Mode)** et anti-flood configurable par les modérateurs dans les grandes communautés.
- **Approbation d'entrée sur lien d'invitation** pour les groupes privés + révocation de lien en 1 clic.
- **Signalements & File de modération (`Report`)** : signaler un message ou un membre, journal d'audit des actions de modération.
- **Rôles plateforme dédiés** : `platform_moderator` (Trust & Safety), `support`, badge `verified`.

### 9. Médias riches, Personnalisation & Intelligence pratique
- **Compression & miniatures asynchrones** (Celery) + bascule transparente vers **S3 / Cloudflare R2** (`django-storages`).
- **Aperçus de liens (OpenGraph)** enrichis automatiquement dans les bulles.
- **GIFs, Stickers & Partage de localisation** (carte statique).
- **Fonds d'écran personnalisés par conversation** (motifs subtils, teintes douces, opacité réglable).
- **Aide intelligente optionnelle (V2+)** : transcription texte des messages vocaux et traduction à la demande d'un message.

---

## Phase V2.3 — PWA Hors-ligne, API Mobile & Sécurité avancée

### 10. PWA & Mode Hors-ligne résilient
- **Application Web Progressive (PWA)** installable sur mobile et desktop (manifest, icônes Vesica, Service Worker).
- **File d'attente hors-ligne (IndexedDB)** : lecture de l'historique récent sans réseau ; les messages envoyés hors-ligne (point 🔴) se resynchronisent et passent automatiquement en 🟠 dès le retour de la connexion.

### 11. API Mobile `/api/v1/` & Écosystème Bots
- **Versioning d'API `/api/v1/`** + contrat d'erreur JSON homogène sur 100 % des endpoints.
- **Authentification JWT** (access + refresh avec rotation et révocation) en complément de la session web, prête pour une app mobile native (Flutter / React Native).
- **Documentation interactive OpenAPI / Swagger** (`drf-spectacular`).
- **API Bots & Webhooks** : création de bots d'automatisation (accueil communauté, alertes externes, commandes `/`).

### 12. Sécurité avancée, Multi-appareils & Industrialisation
- **Verrouillage de conversations (Chat Lock)** par code PIN / mot de passe pour protéger des discussions sensibles.
- **Gestion des appareils & sessions actives** : liste des navigateurs/appareils connectés avec déconnexion à distance.
- **Double authentification (2FA TOTP)** + codes de secours.
- **Chiffrement de bout en bout (E2E)** optionnel sur les conversations privées.
- **Export RGPD** des données personnelles en archive JSON/ZIP générée par Celery.
- **Industrialisation & CI/CD** : tâches Celery Beat automatisées (`setup_periodic_tasks`), pipeline **GitHub Actions** (`ruff check`, `ruff format`, `pytest --cov ≥ 75 %`), observabilité (logs JSON structurés + Sentry).

---

## Annexe — Évolutions prévues sur `UserSettings` (V2)

*(Ajoutés progressivement à chaque phase ; les listes dynamiques — dossiers, appareils/sessions, codes 2FA — restent dans des tables dédiées.)*

| Catégorie | Champ | Valeurs / Type | Rôle |
|---|---|---|---|
| **Confidentialité** | `read_receipts_enabled` | `bool` (défaut `True`) | Activer/désactiver les points verts de lecture (réciproque) |
| **Confidentialité** | `privacy_calls` | `everyone` \| `contacts` \| `nobody` | Qui peut initier un appel WebRTC |
| **Confidentialité** | `privacy_forward_link` | `everyone` \| `contacts` \| `nobody` | Lier mon profil sur les messages transférés |
| **Confidentialité** | `default_disappearing_seconds` | `int` (`0`, `86400`, `604800`, `7776000`) | Durée par défaut des messages éphémères |
| **Sécurité** | `chat_lock_enabled` / `chat_lock_pin_hash` | `bool` / `str` hashé | Verrouillage des conversations sensibles |
| **Sécurité** | `two_factor_enabled` | `bool` (défaut `False`) | Activation de la 2FA TOTP |
| **Notifications** | `dnd_start` / `dnd_end` | `time` (nullable) | Plage horaire *Ne pas déranger* |
| **Notifications** | `notify_message_preview` | `bool` (défaut `True`) | Afficher/masquer le texte dans les Web Push |
| **Confort** | `chat_wallpaper` | `str` (défaut `default`) | Fond d'écran par défaut des conversations |
| **Confort** | `enter_to_send` | `bool` (défaut `True`) | *Entrée* envoie vs retour à la ligne |
| **Confort** | `language` | `fr` \| `en` *(extensible)* | Langue de l'interface, des emails et de l'API |
| **Médias** | `auto_download_media` | `always` \| `wifi_only` \| `never` | Téléchargement auto sur PWA / mobile |

---

## Annexe — Bibliothèques & Packages prévus pour la V2

*(Principe : rester léger, éviter les frameworks JS lourds, et n'installer chaque package qu'au moment de la phase qui l'utilise.)*

### Backend Python / Django

| Package | Phase | Rôle exact |
|---|---|---|
| `django.utils.translation` *(natif Django)* | V2.0 | Internationalisation (`fr`/`en`), fichiers `.po`/`.mo`, traduction des vues, templates et emails |
| `pywebpush` | V2.0 | Envoi de notifications bureau Web Push (protocole VAPID) vers le Service Worker |
| `qrcode` *(+ `Pillow` déjà installé)* | V2.0 / V2.3 | Génération des QR Codes (partage de profil `@pseudo` et configuration 2FA) |
| `markdown-it-py` + `nh3` | V2.1 | Rendu Markdown léger dans les messages + nettoyage HTML ultra-rapide (Rust) anti-XSS |
| `django-storages[s3]` + `boto3` | V2.2 | Stockage des médias compatible S3 : **MinIO en local (Docker)**, Amazon S3 ou Cloudflare R2 en prod sans modifier le code métier |
| `beautifulsoup4` | V2.2 | Extraction sécurisée des métadonnées OpenGraph pour les aperçus de liens (avec garde anti-SSRF) |
| `djangorestframework-simplejwt` | V2.3 | Authentification JWT (access + refresh, rotation et révocation) pour la future app mobile |
| `drf-spectacular` | V2.3 | Génération automatique du schéma OpenAPI 3 et de la documentation Swagger / ReDoc |
| `django-cors-headers` | V2.3 | Gestion stricte des origines CORS pour les clients mobiles ou frontends externes |
| `pyotp` | V2.3 | Génération et vérification des codes 2FA TOTP (Google Authenticator, Authy, etc.) |
| `ruff` | V2.3 | Linter + formateur Python unique (remplace flake8 + black + isort) en local et en CI |
| `sentry-sdk[django,celery]` | V2.3 | Suivi temps réel des erreurs Django/Celery et des performances en production |

### Frontend & Navigateur *(APIs natives — zéro dépendance lourde)*

| Technologie native | Phase | Rôle exact |
|---|---|---|
| `Web Audio API` + `MediaRecorder` | V2.0 / V2.1 | Sons de notification discrets, enregistrement de messages vocaux et dessin de waveform |
| `WebRTC` *(+ `coturn` STUN/TURN en prod)* | V2.2 | Appels audio/vidéo 1-to-1, appels de groupe, partage d'écran et salons vocaux |
| `Service Worker` + `IndexedDB` | V2.3 | PWA installable, réception Web Push et file d'attente hors-ligne (resync auto des points 🔴) |
