# Fonctionnalités V1 — RinoChat (Livré)

**Statut :** ✅ Terminé et vérifié (89/89 tests verts, couverture globale > 85 %)  
**Référence globale :** [PRD.md](PRD.md) · **Schéma DB :** [SCHEMA.md](SCHEMA.md) · **Suite :** [v2_feature.md](v2_feature.md)

---

## 1. Authentification & Sécurité des comptes (`accounts`)
- **Inscription par email + mot de passe** : normalisation email, unicité, complexité stricte (8+ car., majuscule, minuscule, chiffre).
- **Vérification OTP par email** : code à 6 chiffres généré via `secrets.randbelow` (validité 15 min), comparaison temps constant (`hmac.compare_digest`), renvoi d'OTP, redirection automatique si email non vérifié.
- **Connexion & Protection anti-brute-force** : session persistante 30 jours (`HttpOnly`, `SameSite=Lax`), verrouillage temporaire 15 min après 5 échecs, rate limiting (`django-ratelimit`).
- **Mot de passe oublié & réinitialisation** : lien *« Mot de passe oublié ? »* sur la page de connexion, token signé à usage unique (1 h), email de notification après changement.
- **Superadmin & Seeding** : création automatique et idempotente du superadmin via `.env` (`create_default_superuser`), commande `seed_demo` pour les comptes et données de test.
- **Double exposition** : pages HTML + endpoints API REST (DRF).

## 2. Messagerie 1-to-1 temps réel (`chat`)
- **Conversations directes uniques** : contrainte d'unicité ordonnée `(direct_user_low, direct_user_high)`, filtrage anti-IDOR dès le QuerySet (`.for_user(user)`).
- **Nouvelle conversation par email & graphe social** : saisie directe de l'adresse email du destinataire + suggestions intelligentes basées sur les connexions (groupes communs, communautés communes, contacts de 2ᵉ degré, contacts directs), sans jamais exposer d'inconnus ni d'utilisateurs bloqués.
- **Temps réel WebSocket (Django Channels + Redis)** :
  - `/ws/chat/<conversation_id>/` authentifié et vérifié sur l'appartenance active.
  - Événements `message.new`, `message.delivered`, `message.read`, `typing.start`, `typing.stop`, `inbox.update`.
  - Broadcast natif async dans `ChatConsumer` (compatible `channels_redis`).
  - Reconnexion automatique client avec backoff + resynchronisation des messages manqués (`?after_id=`).
- **Pièces jointes sécurisées** : texte (≤ 4 096 car.) et fichiers (≤ 25 Mo : images, PDF, DOCX, TXT, audio) avec détection MIME par magic bytes, blocage d'extensions dangereuses (`.svg`, `.html`, `.js`…) et renommage UUID.
- **Indicateurs de lecture par points colorés** : 🔴 non envoyé / hors ligne, 🟠 envoyé non lu, 🟢 lu en temps réel.
- **Badges non lus & aperçu live** : compteurs séparés sur la sidebar (*Chats*, *Groupes*, *Communautés*) et sur chaque conversation ; mise à jour temps réel du dernier message et remontée en tête de liste.
- **Recherche temps réel** : filtrage instantané des conversations + recherche full-text live dans les messages (PostgreSQL `SearchVector`).
- **Actions rapides dans un chat** : sourdine (`8h`, `1 semaine`, `permanente`, `réactiver`), blocage rapide 1-to-1, épinglage/désépinglage d'un message.

## 3. Groupes privés (`chat`)
- **Création & gestion** : jusqu'à 256 membres, rôles `admin` / `member`, page HTML dédiée (`group_members.html`) + API REST.
- **Membres & invitations** : ajout par email (respecte `privacy_group_invite` et blocages), promotion/rétrogradation, retrait/départ, génération et copie de **liens d'invitation uniques valables 7 jours**.
- **Épinglage de message** : réservé aux administrateurs.

## 4. Communautés thématiques (`communities`)
- **Architecture distincte** : modèles `Community` & `CommunityMember` reliés à un canal général `Conversation(type=community)` (≤ 5 000 membres).
- **Synchronisation automatique** : `sync_community_participant` maintient `ConversationParticipant` aligné avec `CommunityMember` (rôle et accès révoqué si banni/retiré).
- **Découverte & adhésion** : recherche par nom/description, filtre par catégorie (`Tech`, `Sport`, `Musique`, `Autre`), adhésion instantanée (`public`) ou sur validation (`private`).
- **Modération HTML & API** : page dédiée (`community_members.html`) pour approuver/refuser les demandes en attente, nommer des modérateurs, exclure ou bannir.

## 5. Statuts éphémères 24h (`statuses`)
- **Publication** : texte sur fond coloré personnalisable (≤ 700 car., 6 couleurs), image (≤ 10 Mo), vidéo (≤ 50 Mo).
- **Visibilité & vie privée** : visible uniquement par les contacts actifs (groupes ou directs), respecte `privacy_status_visibility`, les blocages et le masquage par contact (`StatusExclusion`).
- **Interface & Visionneuse plein écran façon WhatsApp** : regroupement par contact avec anneau cyan pour les non vus, barres de progression animées (5 s), pause, navigation tap gauche/droite et clavier, enregistrement automatique des vues et tiroir `👁 X vue(s)` réservé à l'auteur.
- **Tâches Celery** : `expire_statuses` (supprime statuts et médias après 24h) et `cleanup_status_views` (anonymise les vues après 7 jours).

## 6. Profil, Paramètres & Modération (`accounts`, `moderation`, `core`)
- **Profil utilisateur** : nom d'affichage, bio (139 car.), upload avatar JPEG/PNG (≤ 5 Mo), initiales automatiques (`User.initials` : prénom + nom).
- **Paramètres (`UserSettings`)** : thème clair/sombre (`data-theme`), 4 polices configurables (`Inter`, `Nunito`, `Mulish`, `Source Sans 3`), préférences de notifications et de confidentialité.
- **Blocage cross-domaines (`BlockedUser`)** : empêche les messages directs, la visibilité mutuelle des statuts et l'ajout en groupe ; page HTML et API de gestion.
- **Suppression de compte** : confirmation par mot de passe, désactivation immédiate et anonymisation différée à 30 jours via Celery (`process_account_deletion`).
- **Transverse & Design System** : logo SVG **Vesica** + favicon, palette **Cyan pur** haute netteté (`#00A8C6` / `#22D3EE`), sidebar minimaliste mobile-first sans header, loader animé au submit, toasts en haut à droite, `LastSeenMiddleware` throttlé 60 s, endpoint `/health/` (DB + Redis).
