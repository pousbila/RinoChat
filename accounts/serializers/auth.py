"""
Serializers d'authentification — accounts/serializers/auth.py

Rôle d'un serializer (rappel AGENT.md §4) :
  Le serializer fait UNE seule chose : valider le FORMAT des données
  entrantes (types, longueurs, champs requis) et les convertir en
  types Python exploitables par le service.

  Il ne contient PAS de logique métier (pas de création d'objet,
  pas de vérification d'unicité email — c'est le rôle du service).

Serializers présents :
  - RegisterSerializer  : validation des données d'inscription
  - LoginSerializer     : validation des données de connexion
"""

from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


class RegisterSerializer(serializers.Serializer):
    """
    Valide les données brutes de la requête d'inscription.

    Champs attendus dans le corps de la requête POST :
      email        (string, requis) — adresse email de l'utilisateur
      password     (string, requis) — mot de passe en clair
      display_name (string, requis) — nom affiché dans l'interface

    Ce serializer ne crée PAS l'utilisateur.
    Il valide uniquement le format, puis la vue délègue au service.

    Pourquoi write_only=True sur password ?
      On ne veut jamais renvoyer le mot de passe dans une réponse API,
      même hashé. write_only=True l'exclut automatiquement de la
      sérialisation en sortie.
    """

    email = serializers.EmailField(
        # EmailField valide automatiquement le format email (présence du @, etc.)
        # max_length cohérent avec le champ email de AbstractUser Django (254 chars)
        max_length=254,
        help_text="Adresse email unique — sera utilisée comme identifiant de connexion.",
    )

    password = serializers.CharField(
        # write_only : ce champ n'apparaît JAMAIS dans les réponses API
        write_only=True,
        # min_length=8 : première barrière de validation (avant le service)
        # Le service vérifiera ensuite majuscule/minuscule/chiffre
        min_length=8,
        # style={'input_type': 'password'} : masque le champ dans l'API browsable DRF
        style={"input_type": "password"},
        help_text="Minimum 8 caractères, 1 majuscule, 1 minuscule, 1 chiffre.",
    )

    display_name = serializers.CharField(
        # PRD §2.5 : nom d'affichage entre 2 et 50 caractères
        min_length=2,
        max_length=50,
        help_text="Nom affiché dans l'interface (2 à 50 caractères).",
    )


class LoginSerializer(serializers.Serializer):
    """
    Valide les données brutes de la requête de connexion.

    Champs attendus dans le corps de la requête POST :
      email    (string, requis) — adresse email
      password (string, requis) — mot de passe en clair

    Ce serializer ne connecte PAS l'utilisateur.
    Il valide le format, puis la vue délègue au service.
    """

    email = serializers.EmailField(
        help_text="Email utilisé à l'inscription.",
    )

    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"},
        help_text="Mot de passe du compte.",
    )
