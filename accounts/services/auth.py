"""
Service d'authentification — accounts/services/auth.py

Principe fondamental (AGENT.md §4) :
  Toute la logique métier vit ICI, jamais dans les vues ni les serializers.
  Les vues appellent ces fonctions et affichent le résultat — c'est tout.

Ce fichier contient :
  - create_user()  : inscription d'un nouvel utilisateur
  - login_user()   : authentification et ouverture de session
  - logout_user()  : fermeture de session

Pourquoi un "service" et pas juste une méthode dans le modèle ?
  Un service est une fonction Python ordinaire (pas liée à une classe Django).
  C'est plus facile à tester unitairement, à réutiliser et à lire.
  La vue appellera ces fonctions sans connaître les détails de validation.
"""

import re

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import BaseUserManager
from django.core.exceptions import ValidationError
from django.http import HttpRequest

from accounts.models import User


def _valider_mot_de_passe(password: str) -> None:
    """
    Valide la complexité du mot de passe selon les règles du PRD §2.1.

    Règles :
      - Minimum 8 caractères
      - Au moins 1 lettre majuscule (A-Z)
      - Au moins 1 lettre minuscule (a-z)
      - Au moins 1 chiffre (0-9)

    Paramètres :
      password : le mot de passe en clair à valider

    Lève :
      ValidationError si une règle n'est pas respectée.

    Pourquoi une fonction séparée ?
      La validation du mot de passe peut être appelée depuis plusieurs
      endroits (inscription, changement de mot de passe). On évite la
      duplication en l'isolant ici.

    Pourquoi les expressions régulières (re.search) ?
      re.search(pattern, string) retourne None si le motif n'est pas trouvé.
      - r'[A-Z]' : cherche n'importe quelle lettre majuscule
      - r'[a-z]' : cherche n'importe quelle lettre minuscule
      - r'[0-9]' : cherche n'importe quel chiffre
    """
    # ── Règle 1 : longueur minimale ──────────────────────────────
    if len(password) < 8:
        raise ValidationError({
            "password": "Le mot de passe doit contenir au moins 8 caractères."
        })

    # ── Règle 2 : au moins une majuscule ─────────────────────────
    # re.search retourne un objet Match si trouvé, None sinon
    if not re.search(r'[A-Z]', password):
        raise ValidationError({
            "password": "Le mot de passe doit contenir au moins une lettre majuscule."
        })

    # ── Règle 3 : au moins une minuscule ─────────────────────────
    if not re.search(r'[a-z]', password):
        raise ValidationError({
            "password": "Le mot de passe doit contenir au moins une lettre minuscule."
        })

    # ── Règle 4 : au moins un chiffre ────────────────────────────
    if not re.search(r'[0-9]', password):
        raise ValidationError({
            "password": "Le mot de passe doit contenir au moins un chiffre."
        })


def create_user(email: str, password: str, display_name: str) -> User:
    """
    Crée et persiste un nouvel utilisateur RinoChat.

    C'est la fonction centrale de l'inscription (PRD §2.1, user story AUTH-01).
    Elle orchestre toutes les étapes : validation → normalisation → création.

    Paramètres :
      email        : adresse email de l'utilisateur (identifiant unique)
      password     : mot de passe en clair (sera hashé avant stockage)
      display_name : nom affiché dans l'interface (2-50 caractères)

    Retourne :
      Une instance User sauvegardée en base de données.

    Lève :
      ValidationError si une validation échoue (email vide, email déjà
      utilisé, mot de passe trop faible, display_name vide).

    Exemple d'utilisation (depuis une vue) :
      try:
          user = create_user(email="alice@example.com",
                             password="Motdepasse1",
                             display_name="Alice")
      except ValidationError as e:
          # afficher l'erreur dans le formulaire
          ...
    """

    # ── ÉTAPE 1 : Validation de l'email ──────────────────────────────────────
    # On vérifie que l'email n'est pas vide avant toute autre chose.
    # strip() supprime les espaces en début/fin pour éviter " " comme email valide.
    if not email or not email.strip():
        raise ValidationError({"email": "L'adresse email est obligatoire."})

    # ── ÉTAPE 2 : Normalisation de l'email ───────────────────────────────────
    # normalize_email() met le domaine en minuscules :
    #   "Alice@EXAMPLE.COM" → "Alice@example.com"
    # Cela évite les doublons dus à la casse du domaine.
    # La partie locale (avant le @) est conservée telle quelle.
    email = BaseUserManager.normalize_email(email)

    # ── ÉTAPE 3 : Vérification de l'unicité de l'email ───────────────────────
    # On vérifie AVANT de hasher le mot de passe (opération coûteuse)
    # pour échouer rapidement si l'email est déjà pris.
    # filter().exists() est plus performant que get() car il ne charge
    # pas l'objet complet depuis la base, il retourne juste True/False.
    if User.objects.filter(email=email).exists():
        raise ValidationError({"email": "Un compte avec cet email existe déjà."})

    # ── ÉTAPE 4 : Validation du display_name ─────────────────────────────────
    if not display_name or not display_name.strip():
        raise ValidationError({"display_name": "Le nom d'affichage est obligatoire."})

    # ── ÉTAPE 5 : Validation du mot de passe ─────────────────────────────────
    # On délègue à la fonction privée _valider_mot_de_passe()
    # qui lève une ValidationError si une règle n'est pas respectée.
    _valider_mot_de_passe(password)

    # ── ÉTAPE 6 : Création de l'utilisateur ──────────────────────────────────
    # User.objects.create_user() est la méthode Django recommandée pour créer
    # un utilisateur. Elle fait 2 choses importantes :
    #   1. Hashe le mot de passe via set_password() (PBKDF2 par défaut)
    #   2. Sauvegarde l'objet en base de données (.save() est appelé)
    #
    # On utilise l'email comme username car notre User utilise l'email
    # comme identifiant principal (pas de username séparé).
    #
    # is_email_verified=False : l'utilisateur doit cliquer sur le lien
    # de confirmation email avant d'être considéré comme vérifié (PRD §2.1).
    # is_active=True : le compte existe et peut se connecter
    # (la vérification email est une étape séparée, pas un blocage de connexion).
    user = User.objects.create_user(
        username=email,          # username requis par AbstractUser — on met l'email
        email=email,
        password=password,       # sera hashé automatiquement par create_user()
        display_name=display_name,
        is_email_verified=False, # PRD §2.1 : non vérifié jusqu'au clic sur le lien
        is_active=True,          # le compte est actif dès la création
    )

    return user


def login_user(request: HttpRequest, email: str, password: str) -> User:
    """
    Authentifie un utilisateur et ouvre sa session Django.

    Django gère les sessions via un cookie sécurisé (HttpOnly, SameSite=Lax).
    Après login(), toutes les requêtes suivantes avec ce cookie sont
    automatiquement associées à cet utilisateur via request.user.

    Paramètres :
      request  : la requête HTTP Django (nécessaire pour ouvrir la session)
      email    : email de l'utilisateur
      password : mot de passe en clair (comparé au hash en base)

    Retourne :
      L'instance User authentifiée.

    Lève :
      ValidationError si les identifiants sont incorrects ou si le
      compte n'existe pas.

    Pourquoi authenticate() et pas User.objects.get() + check_password() ?
      authenticate() est la méthode officielle Django. Elle gère :
      - la vérification du mot de passe via le backend d'auth configuré
      - is_active=False (retourne None si le compte est désactivé)
      Elle est extensible (OAuth, LDAP, etc.) sans changer le service.
    """
    # authenticate() retourne l'User si email+password correspondent,
    # None sinon (compte inexistant, mauvais mot de passe, ou is_active=False)
    user = authenticate(request, username=email, password=password)

    if user is None:
        raise ValidationError({
            "non_field_errors": "Email ou mot de passe incorrect."
        })

    # login() crée la session côté serveur et envoie le cookie de session
    # au navigateur. Toutes les requêtes suivantes seront authentifiées.
    login(request, user)
    return user


def logout_user(request: HttpRequest) -> None:
    """
    Ferme la session de l'utilisateur connecté.

    logout() supprime les données de session côté serveur et invalide
    le cookie de session. L'utilisateur devra se reconnecter.

    Paramètres :
      request : la requête HTTP Django (contient la session à fermer)
    """
    logout(request)
