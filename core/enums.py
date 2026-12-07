"""Énumérations métier partagées (TextChoices) pour tout RinoChat (SCHEMA.md)."""

from django.db import models


class ConversationType(models.TextChoices):
    DIRECT = "direct", "Direct"
    GROUP = "group", "Groupe"
    COMMUNITY = "community", "Communauté"
    SAVED = "saved", "Messages enregistrés"


class ParticipantRole(models.TextChoices):
    ADMIN = "admin", "Administrateur"
    MEMBER = "member", "Membre"
    OWNER = "owner", "Propriétaire"
    MODERATOR = "moderator", "Modérateur"


class MessageStatus(models.TextChoices):
    SENT = "sent", "Envoyé"
    DELIVERED = "delivered", "Livré"
    READ = "read", "Lu"


class StatusType(models.TextChoices):
    TEXT = "text", "Texte"
    IMAGE = "image", "Image"
    VIDEO = "video", "Vidéo"


class CommunityCategory(models.TextChoices):
    TECH = "tech", "Tech"
    SPORT = "sport", "Sport"
    MUSIC = "music", "Musique"
    OTHER = "other", "Autre"


class CommunityVisibility(models.TextChoices):
    PUBLIC = "public", "Publique"
    PRIVATE = "private", "Privée"


class CommunityRole(models.TextChoices):
    OWNER = "owner", "Propriétaire"
    MODERATOR = "moderator", "Modérateur"
    MEMBER = "member", "Membre"


class MembershipStatus(models.TextChoices):
    ACTIVE = "active", "Actif"
    PENDING = "pending", "En attente"
    BANNED = "banned", "Banni"


class NotifyMode(models.TextChoices):
    ALL = "all", "Tout"
    MENTIONS = "mentions", "Mentions seulement"
    NONE = "none", "Rien"


class NotifyCommunityMode(models.TextChoices):
    ALL = "all", "Tout"
    NONE = "none", "Rien"


class PrivacyLevel(models.TextChoices):
    EVERYONE = "everyone", "Tout le monde"
    CONTACTS = "contacts", "Mes contacts"
    NOBODY = "nobody", "Personne"


class GroupInvitePrivacy(models.TextChoices):
    EVERYONE = "everyone", "Tout le monde"
    CONTACTS = "contacts", "Mes contacts"


class StatusVisibility(models.TextChoices):
    CONTACTS = "contacts", "Mes contacts"
    NOBODY = "nobody", "Personne"


class FontFamily(models.TextChoices):
    INTER = "inter", "Inter"
    NUNITO = "nunito", "Nunito"
    MULISH = "mulish", "Mulish"
    SOURCE_SANS = "source_sans", "Source Sans 3"


class ThemeMode(models.TextChoices):
    LIGHT = "light", "Clair"
    DARK = "dark", "Sombre"


class LanguageChoice(models.TextChoices):
    FR = "fr", "Français"
    EN = "en", "English"


class AvailabilityStatus(models.TextChoices):
    AVAILABLE = "available", "Disponible"
    BUSY = "busy", "Occupé"
    DND = "dnd", "Ne pas déranger"


class AutoDownloadMode(models.TextChoices):
    ALWAYS = "always", "Toujours"
    WIFI_ONLY = "wifi_only", "Wi-Fi uniquement"
    NEVER = "never", "Jamais"


class PlatformRole(models.TextChoices):
    USER = "user", "Utilisateur"
    SUPPORT = "support", "Support"
    PLATFORM_MODERATOR = "platform_moderator", "Modérateur plateforme"


class StatusPrivacyMode(models.TextChoices):
    CONTACTS = "contacts", "Mes contacts"
    CONTACTS_EXCEPT = "contacts_except", "Mes contacts sauf…"
    ONLY_SHARE_WITH = "only_share_with", "Partager uniquement avec…"


class CallType(models.TextChoices):
    AUDIO = "audio", "Audio"
    VIDEO = "video", "Vidéo"
    HUDDLE = "huddle", "Salon vocal"


class CallStatus(models.TextChoices):
    RINGING = "ringing", "Sonnerie"
    ONGOING = "ongoing", "En cours"
    ENDED = "ended", "Terminé"
    MISSED = "missed", "Manqué"
    DECLINED = "declined", "Refusé"


class ReportReason(models.TextChoices):
    SPAM = "spam", "Spam / Publicité"
    HARASSMENT = "harassment", "Harcèlement"
    ABUSE = "abuse", "Contenu abusif"
    OTHER = "other", "Autre"


class ReportStatus(models.TextChoices):
    OPEN = "open", "Ouvert"
    REVIEWED = "reviewed", "En cours"
    RESOLVED = "resolved", "Résolu"
    DISMISSED = "dismissed", "Rejeté"


class JoinRequestStatus(models.TextChoices):
    PENDING = "pending", "En attente"
    APPROVED = "approved", "Approuvée"
    REJECTED = "rejected", "Refusée"
