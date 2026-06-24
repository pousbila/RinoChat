"""
Vues d'authentification — accounts/views/auth.py

Principe fondamental (AGENT.md §4) :
  Une vue est FINE : elle reçoit la requête, valide le format via
  le serializer, délègue la logique au service, et retourne une réponse.
  Zéro logique métier ici.

Flux d'une requête d'inscription :
  POST /api/accounts/register/
    → RegisterView.post()
      → RegisterSerializer (valide le format)
        → create_user() dans services/auth.py (logique métier)
          → Response 201 ou 400

Vues présentes :
  - RegisterView  : POST /api/accounts/register/
  - LoginView     : POST /api/accounts/login/
  - LogoutView    : POST /api/accounts/logout/
"""

from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers.auth import LoginSerializer, RegisterSerializer
from accounts.services.auth import create_user, login_user, logout_user


class RegisterView(APIView):
    """
    Endpoint d'inscription — crée un nouveau compte utilisateur.

    Méthode : POST /api/accounts/register/
    Auth     : non requise (AllowAny)

    Corps de la requête (JSON) :
      {
        "email": "alice@example.com",
        "password": "Motdepasse1",
        "display_name": "Alice"
      }

    Réponses :
      201 Created     → compte créé avec succès
      400 Bad Request → données invalides (format ou règles métier)

    Pourquoi AllowAny ?
      Un utilisateur non connecté doit pouvoir s'inscrire.
      Par défaut, DRF exige IsAuthenticated (configuré dans base.py).
      On surcharge ici avec AllowAny pour cette vue publique.
    """

    # Surcharge la permission globale IsAuthenticated définie dans base.py
    permission_classes = [AllowAny]

    def post(self, request):
        """
        Traite la requête d'inscription.

        Étape 1 : Le serializer valide le FORMAT (types, longueurs).
        Étape 2 : Le service valide les RÈGLES MÉTIER (unicité email,
                  complexité mot de passe) et crée l'utilisateur.
        Étape 3 : On retourne 201 avec les données publiques de l'utilisateur.
        """
        # ── Étape 1 : Validation du format ────────────────────────────────
        # is_valid() déclenche la validation des champs du serializer.
        # raise_exception=True retourne automatiquement une 400 si invalide,
        # sans avoir à écrire if not serializer.is_valid(): return Response(...)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # ── Étape 2 : Délégation au service ───────────────────────────────
        # validated_data est un dict Python propre, prêt à utiliser.
        # On attrape ValidationError du service pour retourner une 400.
        try:
            user = create_user(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                display_name=serializer.validated_data["display_name"],
            )
        except ValidationError as e:
            # e.message_dict contient les erreurs par champ :
            # {"email": ["Un compte avec cet email existe déjà."]}
            return Response(
                {"errors": e.message_dict},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # ── Étape 3 : Réponse de succès ────────────────────────────────────
        # On ne retourne JAMAIS le mot de passe dans la réponse.
        # On retourne uniquement les données publiques du nouvel utilisateur.
        return Response(
            {
                "message": "Compte créé avec succès. Vérifiez votre email pour activer votre compte.",
                "user": {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                    "is_email_verified": user.is_email_verified,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """
    Endpoint de connexion — ouvre une session Django.

    Méthode : POST /api/accounts/login/
    Auth     : non requise (AllowAny)

    Corps de la requête (JSON) :
      {
        "email": "alice@example.com",
        "password": "Motdepasse1"
      }

    Réponses :
      200 OK          → connexion réussie, session ouverte (cookie envoyé)
      400 Bad Request → identifiants incorrects ou format invalide
    """

    permission_classes = [AllowAny]

    def post(self, request):
        """Authentifie l'utilisateur et ouvre sa session."""

        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = login_user(
                request=request,
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
            )
        except ValidationError as e:
            return Response(
                {"errors": e.message_dict},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "message": "Connexion réussie.",
                "user": {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                },
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """
    Endpoint de déconnexion — ferme la session Django.

    Méthode : POST /api/accounts/api/logout/
    Auth     : requise (IsAuthenticated)

    Réponses :
      200 OK → session fermée avec succès
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Ferme la session de l'utilisateur connecté."""
        logout_user(request)
        return Response(
            {"message": "Déconnexion réussie."},
            status=status.HTTP_200_OK,
        )


# ════════════════════════════════════════════════════════════
# Vues HTML (rendu de templates Django)
# ════════════════════════════════════════════════════════════

from django.views import View


class RegisterPageView(View):
    """
    Vue HTML d'inscription.

    GET  /accounts/register/ → affiche le formulaire vide
    POST /accounts/register/ → traite le formulaire, redirige si succès

    Pourquoi une View Django classique et pas une APIView DRF ?
      Les templates Django sont rendus via render() de Django, pas via
      Response() de DRF. On utilise la classe View de base pour les pages HTML.
    """

    def get(self, request):
        """Affiche le formulaire d'inscription vide."""
        # Si l'utilisateur est déjà connecté, pas besoin de s'inscrire
        if request.user.is_authenticated:
            return redirect("/chat/")
        return render(request, "accounts/register.html")

    def post(self, request):
        """
        Traite le formulaire d'inscription soumis.
        En cas d'erreur, re-affiche le formulaire avec les erreurs et
        les données saisies (pour ne pas perdre ce que l'utilisateur a tapé).
        """
        # Récupère les données du formulaire HTML (POST body)
        email = request.POST.get("email", "")
        password = request.POST.get("password", "")
        display_name = request.POST.get("display_name", "")

        # Validation du format via le serializer
        serializer = RegisterSerializer(data={
            "email": email,
            "password": password,
            "display_name": display_name,
        })

        if not serializer.is_valid():
            # Re-affiche le formulaire avec les erreurs de format
            return render(request, "accounts/register.html", {
                "errors": serializer.errors,
                "form_data": {"email": email, "display_name": display_name},
            })

        # Délègue la création au service
        try:
            create_user(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                display_name=serializer.validated_data["display_name"],
            )
        except ValidationError as e:
            return render(request, "accounts/register.html", {
                "errors": e.message_dict,
                "form_data": {"email": email, "display_name": display_name},
            })

        # Succès : redirige vers la page de connexion
        # On ne connecte pas automatiquement car l'email doit être vérifié
        return redirect("/accounts/login/?registered=1")


class LoginPageView(View):
    """
    Vue HTML de connexion.

    GET  /accounts/login/ → affiche le formulaire de connexion
    POST /accounts/login/ → authentifie et redirige vers /chat/
    """

    def get(self, request):
        """Affiche le formulaire de connexion."""
        if request.user.is_authenticated:
            return redirect("/chat/")
        return render(request, "accounts/login.html")

    def post(self, request):
        """Traite le formulaire de connexion."""
        email = request.POST.get("email", "")
        password = request.POST.get("password", "")

        serializer = LoginSerializer(data={"email": email, "password": password})

        if not serializer.is_valid():
            return render(request, "accounts/login.html", {
                "errors": serializer.errors,
                "form_data": {"email": email},
            })

        try:
            login_user(
                request=request,
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
            )
        except ValidationError as e:
            return render(request, "accounts/login.html", {
                "errors": e.message_dict,
                "form_data": {"email": email},
            })

        # Succès : redirige vers la liste des conversations (PRD §2.1)
        return redirect("/chat/")
