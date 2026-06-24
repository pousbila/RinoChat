# Schéma de base de données — RinoChat V1

```mermaid
erDiagram
    User {
        uuid id PK
        string email UK "unique, non modifiable V1"
        string password_hash
        string display_name
        string avatar_url "nullable"
        string bio "nullable, max 139"
        boolean is_active
        boolean is_email_verified
        datetime last_seen_at "nullable"
        boolean is_online
        datetime deletion_requested_at "nullable"
        datetime created_at
        datetime updated_at
    }

    UserSettings {
        uuid id PK
        uuid user_id FK,UK "1-to-1 avec User"
        enum notify_direct "all | mentions | none"
        enum notify_group "all | mentions | none"
        enum notify_community "all | none"
        boolean notify_status_updates
        boolean notify_sound
        boolean notify_web_push
        enum privacy_last_seen "everyone | contacts | nobody"
        enum privacy_online "everyone | contacts | nobody"
        enum privacy_avatar "everyone | contacts | nobody"
        enum privacy_group_invite "everyone | contacts"
        enum privacy_status_visibility "contacts | nobody"
        enum font_family "inter | nunito | mulish | source_sans  default=inter"
        datetime updated_at
    }

    Conversation {
        uuid id PK
        enum type "direct | group | community"
        string name "nullable, obligatoire si group ou community"
        string avatar_url "nullable"
        uuid created_by_id FK "nullable"
        uuid direct_user_low_id FK "nullable, min(user_a, user_b)"
        uuid direct_user_high_id FK "nullable, max(user_a, user_b)"
        uuid pinned_message_id FK "nullable"
        datetime created_at
        datetime updated_at
    }

    ConversationParticipant {
        uuid id PK
        uuid conversation_id FK
        uuid user_id FK
        enum role "NULL si direct | admin|membre si group | owner|moderator|member si community"
        datetime muted_until "nullable, sourdine"
        datetime joined_at
        datetime left_at "nullable"
    }

    Message {
        uuid id PK
        uuid conversation_id FK
        uuid sender_id FK
        text content "nullable, max 4096"
        string attachment_url "nullable"
        string attachment_mime "nullable"
        string attachment_name "nullable"
        int attachment_size_bytes "nullable"
        enum status "sent | delivered | read"
        tsvector search_vector "index full-text PostgreSQL"
        datetime created_at
        datetime updated_at
    }

    Status {
        uuid id PK
        uuid user_id FK
        enum type "text | image | video"
        text content "nullable, max 700"
        string media_url "nullable"
        string background_color "nullable, type text"
        datetime expires_at "created_at + 24h"
        datetime created_at
    }

    StatusView {
        uuid id PK
        uuid status_id FK
        uuid viewer_id FK
        datetime viewed_at
    }

    Community {
        uuid id PK
        string name UK
        text description "max 500"
        enum category "tech | sport | music | other"
        enum visibility "public | private"
        string avatar_url "nullable"
        uuid owner_id FK
        uuid conversation_id FK,UK "canal général, Conversation.type=community"
        int max_members "defaut 5000"
        datetime created_at
        datetime updated_at
    }

    CommunityMember {
        uuid id PK
        uuid community_id FK
        uuid user_id FK
        enum role "owner | moderator | member"
        enum membership_status "active | pending | banned"
        datetime joined_at
    }

    BlockedUser {
        uuid id PK
        uuid blocker_id FK
        uuid blocked_id FK
        datetime created_at
    }

    User ||--|| UserSettings : "configure"
    User ||--o{ ConversationParticipant : "participe"
    Conversation ||--o{ ConversationParticipant : "a"
    User ||--o{ Conversation : "cree"
    User ||--o{ Message : "envoie"
    Conversation ||--o{ Message : "contient"
    Conversation ||--o| Message : "epingle"
    User ||--o{ Status : "publie"
    Status ||--o{ StatusView : "recoit"
    User ||--o{ StatusView : "consulte"
    User ||--o{ Community : "possede"
    Community ||--|| Conversation : "canal_general"
    Community ||--o{ CommunityMember : "a"
    User ||--o{ CommunityMember : "adhere"
    User ||--o{ BlockedUser : "bloque"
    User ||--o{ BlockedUser : "est_bloque_par"
```

## Légende

| Symbole / terme | Signification |
|-----------------|---------------|
| `PK` | Clé primaire (`uuid`, généré côté application ou PostgreSQL `gen_random_uuid()`) |
| `FK` | Clé étrangère |
| `UK` | Contrainte d'unicité |
| `direct_user_low` / `direct_user_high` | Paire ordonnée d'utilisateurs pour les conversations directes ; **unicité** `(direct_user_low_id, direct_user_high_id)` lorsque `type = direct` |
| `Conversation.type` | `direct` (2 participants exactement), `group` (≤ 256 participants, privé sur invitation) ou `community` (canal général d'une communauté, ≤ 5 000 participants) |
| `ConversationParticipant.role` | Selon `Conversation.type` : `NULL` (ou valeur fixe) si `direct` ; `admin` \| `membre` si `group` ; `owner` \| `moderator` \| `member` si `community` — **doit rester synchronisé avec `CommunityMember.role`** pour les conversations de type `community` |
| `Community` | Entité distincte d'un groupe simple ; chaque communauté possède **une** `Conversation` dédiée (`type = community`, canal « général ») référencée par `conversation_id` |
| `CommunityMember.role` | `owner`, `moderator` ou `member` — source de vérité pour l'adhésion communauté ; le `role` du `ConversationParticipant` associé doit refléter la même valeur |
| `CommunityMember.membership_status` | `pending` pour les demandes d'adhésion aux communautés privées ; `active` une fois approuvé |
| `Message.status` | Accusés de réception V1 : `sent` → `delivered` → `read` (1-to-1 et groupes, modèle simplifié) |
| `Status.expires_at` | Suppression automatique par tâche Celery ; `StatusView` conservées 7 jours puis anonymisées |
| `BlockedUser` | **Unicité** `(blocker_id, blocked_id)` ; empêche messages, visibilité mutuelle des statuts et ajout en groupe |
| `UserSettings` | Relation 1-to-1 avec `User` ; stocke préférences notifications et confidentialité du PRD §2.5 |
| `font_family` | Police d'affichage choisie par l'utilisateur dans Paramètres. Valeurs : `inter` (défaut), `nunito`, `mulish`, `source_sans`. Stockée en base, appliquée via `body[data-font="..."]` dans les templates. |
| `ConversationParticipant` | **Unicité** `(conversation_id, user_id)` ; gère aussi la sourdine par conversation (`muted_until`) |
| `CommunityMember` | **Unicité** `(community_id, user_id)` |
| `StatusView` | **Unicité** `(status_id, viewer_id)` |

**Index recommandés (PRD §4.6) :** `(conversation_id, created_at)` sur `Message` ; `(user_id, expires_at)` sur `Status` ; index GIN sur `Message.search_vector`.
