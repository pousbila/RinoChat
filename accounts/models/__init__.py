"""
Package models de l'app accounts.

Exporte tous les modèles publics pour permettre l'import simplifié :
  from accounts.models import User, UserSettings

L'ordre d'import respecte les dépendances :
  User doit être défini avant UserSettings (FK user_id).
"""

from .user import User

__all__ = ["User"]
