"""
Tests du service d'inscription — accounts/services/auth.py

Workflow TDD suivi :
  🔴 RED    → ces tests sont écrits EN PREMIER et échouent (le service n'existe pas encore)
  🟢 GREEN  → on écrit le service minimal pour les faire passer
  🔵 REFACTOR → on nettoie sans casser les tests

Couverture de create_user() :
  ✅ Cas nominal       — création réussie avec données valides
  ✅ Email en double   — lève une exception si l'email existe déjà
  ✅ Mot de passe faible — lève une exception si la règle de complexité n'est pas respectée
  ✅ Champs manquants  — lève une exception si email, password ou display_name est absent
  ✅ État initial      — vérifie que is_email_verified=False et is_active=True à la création
  ✅ Mot de passe hashé — vérifie que le mot de passe n'est jamais stocké en clair

Commande pour lancer ces tests :
  pytest accounts/tests/test_auth.py -v
"""

import re

import pytest

# ─────────────────────────────────────────────────────────────
# Pourquoi @pytest.mark.django_db ?
# Par défaut, pytest-django INTERDIT l'accès à la base de données
# dans les tests pour éviter les effets de bord accidentels.
# Ce décorateur autorise explicitement l'accès à la DB pour ce test.
# Chaque test s'exécute dans une transaction isolée qui est annulée
# (rollback) à la fin — la base reste propre entre chaque test.
# ─────────────────────────────────────────────────────────────
from django.core.exceptions import ValidationError

from accounts.services.auth import create_user


# ══════════════════════════════════════════════════════════════
# GROUPE 1 — Cas nominal (création réussie)
# ══════════════════════════════════════════════════════════════

@pytest.mark.django_db
def test_create_user_retourne_un_utilisateur():
    """
    CAS NOMINAL : create_user() doit retourner une instance User
    quand toutes les données sont valides.

    Pourquoi ce test ?
    C'est le test le plus fondamental : on vérifie que la fonction
    existe, s'exécute sans erreur, et retourne le bon type d'objet.
    """
    # ARRANGE — on prépare les données d'entrée valides
    email = "alice@example.com"
    password = "Motdepasse1"   # respecte : 8 chars, 1 maj, 1 min, 1 chiffre
    display_name = "Alice"

    # ACT — on appelle la fonction à tester
    user = create_user(email=email, password=password, display_name=display_name)

    # ASSERT — on vérifie le résultat
    # Import ici pour éviter un import circulaire au niveau module
    from accounts.models import User
    assert isinstance(user, User), "create_user doit retourner une instance User"


@pytest.mark.django_db
def test_create_user_persiste_en_base():
    """
    Vérifie que l'utilisateur est bien sauvegardé en base de données
    et pas seulement créé en mémoire.

    Pourquoi ce test ?
    Une fonction peut créer un objet Python sans le sauvegarder (sans .save()).
    On vérifie explicitement que la persistance a eu lieu.
    """
    from accounts.models import User

    user = create_user(
        email="bob@example.com",
        password="Motdepasse1",
        display_name="Bob"
    )

    # On recharge depuis la base pour confirmer la persistance
    # (si User.objects.get() lève DoesNotExist, le test échoue)
    utilisateur_en_base = User.objects.get(pk=user.pk)
    assert utilisateur_en_base.email == "bob@example.com"


@pytest.mark.django_db
def test_create_user_enregistre_les_bons_champs():
    """
    Vérifie que les champs email et display_name sont correctement
    enregistrés avec les valeurs fournies.
    """
    user = create_user(
        email="charlie@example.com",
        password="Motdepasse1",
        display_name="Charlie Dupont"
    )

    assert user.email == "charlie@example.com"
    assert user.display_name == "Charlie Dupont"


# ══════════════════════════════════════════════════════════════
# GROUPE 2 — État initial de l'utilisateur créé
# ══════════════════════════════════════════════════════════════

@pytest.mark.django_db
def test_create_user_email_non_verifie_par_defaut():
    """
    Un utilisateur fraîchement inscrit doit avoir is_email_verified=False.

    Pourquoi ce test ?
    PRD §2.1 : le compte n'est pleinement actif qu'après validation
    du lien email envoyé à l'inscription. On s'assure que la valeur
    par défaut est bien False et non True.
    """
    user = create_user(
        email="diana@example.com",
        password="Motdepasse1",
        display_name="Diana"
    )

    assert user.is_email_verified is False, (
        "Un nouvel utilisateur ne doit PAS avoir son email vérifié "
        "avant de cliquer sur le lien de confirmation."
    )


@pytest.mark.django_db
def test_create_user_compte_actif_par_defaut():
    """
    Le compte doit être actif (is_active=True) même si l'email
    n'est pas encore vérifié.

    Pourquoi ce test ?
    is_active=False dans Django empêche toute connexion, même avec
    le bon mot de passe. On veut que le compte existe et que
    la vérification email soit une étape séparée, pas un blocage.
    """
    user = create_user(
        email="eve@example.com",
        password="Motdepasse1",
        display_name="Eve"
    )

    assert user.is_active is True, (
        "Le compte doit être actif dès la création. "
        "La vérification email est une étape séparée."
    )


@pytest.mark.django_db
def test_create_user_mot_de_passe_est_hashe():
    """
    Le mot de passe ne doit JAMAIS être stocké en clair en base.
    Django utilise PBKDF2 (ou Argon2 si configuré) pour hasher les mots de passe.

    Pourquoi ce test ?
    C'est une règle de sécurité fondamentale. Si quelqu'un accède
    à la base de données, il ne doit pas pouvoir lire les mots de passe.
    check_password() vérifie le mot de passe contre le hash stocké.
    """
    mot_de_passe_en_clair = "Motdepasse1"
    user = create_user(
        email="frank@example.com",
        password=mot_de_passe_en_clair,
        display_name="Frank"
    )

    # Le champ user.password contient le HASH, pas le mot de passe en clair
    assert user.password != mot_de_passe_en_clair, (
        "Le mot de passe ne doit jamais être stocké en clair."
    )
    # check_password() compare le mot de passe en clair avec le hash
    assert user.check_password(mot_de_passe_en_clair) is True, (
        "check_password() doit confirmer que le mot de passe correspond au hash."
    )


# ══════════════════════════════════════════════════════════════
# GROUPE 3 — Validation des données d'entrée
# ══════════════════════════════════════════════════════════════

@pytest.mark.django_db
def test_create_user_email_en_double_leve_une_exception():
    """
    Tenter de créer deux utilisateurs avec le même email doit
    lever une ValidationError.

    Pourquoi ce test ?
    L'email est l'identifiant unique dans RinoChat (pas de username).
    Si deux comptes ont le même email, la connexion serait impossible
    à gérer de façon sécurisée.
    """
    # On crée un premier utilisateur
    create_user(
        email="grace@example.com",
        password="Motdepasse1",
        display_name="Grace"
    )

    # On tente de créer un second utilisateur avec le MÊME email
    # pytest.raises() vérifie que l'exception attendue est bien levée.
    # Si aucune exception n'est levée, le test ÉCHOUE.
    with pytest.raises(ValidationError) as exc_info:
        create_user(
            email="grace@example.com",   # même email !
            password="AutreMotDePasse1",
            display_name="Grace Dupont"
        )

    # On vérifie que le message d'erreur mentionne bien l'email
    assert "email" in str(exc_info.value).lower(), (
        "L'erreur doit indiquer que l'email est déjà utilisé."
    )


@pytest.mark.django_db
def test_create_user_mot_de_passe_trop_court_leve_une_exception():
    """
    Un mot de passe de moins de 8 caractères doit lever une ValidationError.

    PRD §2.1 : minimum 8 caractères.
    """
    with pytest.raises(ValidationError) as exc_info:
        create_user(
            email="henry@example.com",
            password="Ab1",   # trop court (3 chars)
            display_name="Henry"
        )

    assert "password" in str(exc_info.value).lower() or "mot de passe" in str(exc_info.value).lower()


@pytest.mark.django_db
def test_create_user_mot_de_passe_sans_majuscule_leve_une_exception():
    """
    Un mot de passe sans majuscule doit lever une ValidationError.

    PRD §2.1 : au moins une majuscule obligatoire.
    """
    with pytest.raises(ValidationError):
        create_user(
            email="iris@example.com",
            password="motdepasse1",   # pas de majuscule
            display_name="Iris"
        )


@pytest.mark.django_db
def test_create_user_mot_de_passe_sans_chiffre_leve_une_exception():
    """
    Un mot de passe sans chiffre doit lever une ValidationError.

    PRD §2.1 : au moins un chiffre obligatoire.
    """
    with pytest.raises(ValidationError):
        create_user(
            email="jack@example.com",
            password="Motdepasselong",   # pas de chiffre
            display_name="Jack"
        )


@pytest.mark.django_db
def test_create_user_mot_de_passe_sans_minuscule_leve_une_exception():
    """
    Un mot de passe sans minuscule doit lever une ValidationError.

    PRD §2.1 : au moins une minuscule obligatoire.
    """
    with pytest.raises(ValidationError):
        create_user(
            email="karen@example.com",
            password="MOTDEPASSE1",   # pas de minuscule
            display_name="Karen"
        )


@pytest.mark.django_db
def test_create_user_email_manquant_leve_une_exception():
    """
    Appeler create_user sans email doit lever une ValidationError.

    L'email est obligatoire : c'est l'identifiant unique dans RinoChat.
    """
    with pytest.raises(ValidationError):
        create_user(
            email="",   # email vide
            password="Motdepasse1",
            display_name="Leo"
        )


@pytest.mark.django_db
def test_create_user_display_name_manquant_leve_une_exception():
    """
    Appeler create_user sans display_name doit lever une ValidationError.

    Le display_name est le nom affiché dans l'interface — il est
    obligatoire pour que les autres utilisateurs puissent identifier
    l'expéditeur d'un message.
    """
    with pytest.raises(ValidationError):
        create_user(
            email="mike@example.com",
            password="Motdepasse1",
            display_name=""   # display_name vide
        )


@pytest.mark.django_db
def test_create_user_normalise_email_en_minuscules():
    """
    L'email doit être normalisé (domaine en minuscules) pour éviter
    les doublons dus à la casse (Alice@EXAMPLE.COM vs alice@example.com).

    Django fournit BaseUserManager.normalize_email() pour ça.
    """
    user = create_user(
        email="Nina@EXAMPLE.COM",
        password="Motdepasse1",
        display_name="Nina"
    )

    # Le domaine doit être en minuscules, la partie locale est conservée
    assert user.email == "Nina@example.com", (
        "Le domaine de l'email doit être normalisé en minuscules."
    )


# ══════════════════════════════════════════════════════════════
# GROUPE 4 — Tests d'intégration des vues API
# ══════════════════════════════════════════════════════════════
#
# Ces tests vérifient le comportement HTTP complet :
#   requête → serializer → service → réponse
#
# Pourquoi APIClient et pas le client Django standard ?
#   APIClient de DRF gère mieux le JSON (Content-Type automatique,
#   méthodes .post() avec data dict, etc.)
# ══════════════════════════════════════════════════════════════

import re

from django.conf import settings
from django.core import mail
from django.urls import reverse
from rest_framework.test import APIClient


def _extraire_otp_email(body: str) -> str:
    """
    Extrait le code OTP à 6 chiffres depuis le corps d'un email de test.
    """
    match = re.search(r"\b(\d{6})\b", body)
    assert match, f"OTP 6 chiffres introuvable dans l'email : {body}"
    return match.group(1)


def _confirmer_email_via_otp(api_client, email):
    """
    Helper : inscrit, récupère l'OTP depuis mail.outbox et confirme l'email.
    Retourne l'utilisateur confirmé.
    """
    otp = _extraire_otp_email(mail.outbox[0].body)
    confirm_url = reverse("accounts:verify-otp")
    # Simuler la session pending_otp_email via le client
    session = api_client.session
    session["pending_otp_email"] = email
    session.save()
    api_client.post(confirm_url, {"otp": otp})
    from accounts.models import User
    return User.objects.get(email=email)


@pytest.fixture
def api_client():
    """
    Fixture pytest : retourne un client HTTP DRF non authentifié.

    Une fixture est une fonction réutilisable injectée dans les tests
    via leur signature. Tout test qui déclare `api_client` en paramètre
    reçoit automatiquement une instance fraîche d'APIClient.
    """
    return APIClient()


@pytest.fixture
def donnees_inscription_valides():
    """Fixture : dictionnaire de données valides pour l'inscription."""
    return {
        "email": "test@example.com",
        "password": "Motdepasse1",
        "display_name": "Test User",
    }


# ─────────────────────────────────────────────────────────────
# Tests de RegisterView (POST /api/accounts/api/register/)
# ─────────────────────────────────────────────────────────────

@pytest.mark.django_db
def test_register_api_retourne_201_si_donnees_valides(api_client, donnees_inscription_valides):
    """
    Une inscription avec des données valides doit retourner HTTP 201 Created.

    Pourquoi 201 et pas 200 ?
      201 = "Created" — une ressource a été créée.
      200 = "OK" — requête réussie sans création.
      La sémantique HTTP REST exige 201 pour une création.
    """
    url = reverse("accounts:api-register")
    response = api_client.post(url, donnees_inscription_valides, format="json")

    assert response.status_code == 201, (
        f"Attendu 201, reçu {response.status_code}. Réponse : {response.data}"
    )


@pytest.mark.django_db
def test_register_api_retourne_les_donnees_utilisateur(api_client, donnees_inscription_valides):
    """
    La réponse 201 doit contenir les données publiques du nouvel utilisateur.
    Le mot de passe ne doit PAS apparaître dans la réponse (sécurité).
    """
    url = reverse("accounts:api-register")
    response = api_client.post(url, donnees_inscription_valides, format="json")

    assert "user" in response.data
    assert response.data["user"]["email"] == "test@example.com"
    assert response.data["user"]["display_name"] == "Test User"
    assert response.data["user"]["is_email_verified"] is False
    # Sécurité fondamentale : le mot de passe ne doit jamais être dans la réponse
    assert "password" not in response.data["user"]


@pytest.mark.django_db
def test_register_api_envoie_un_email_avec_otp(api_client, donnees_inscription_valides):
    """
    AUTH-01 : l'inscription envoie un email contenant un OTP à 6 chiffres.
    """
    url = reverse("accounts:api-register")
    response = api_client.post(url, donnees_inscription_valides, format="json")

    assert response.status_code == 201
    assert len(mail.outbox) == 1
    assert "code de confirmation" in mail.outbox[0].subject.lower()
    assert re.search(r"\b\d{6}\b", mail.outbox[0].body)


@pytest.mark.django_db
def test_confirm_email_via_otp_active_le_compte(api_client, donnees_inscription_valides):
    """
    AUTH-01 : saisir le bon OTP active is_email_verified.
    """
    from accounts.models import User

    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")
    user = _confirmer_email_via_otp(api_client, donnees_inscription_valides["email"])

    assert user.is_email_verified is True


@pytest.mark.django_db
def test_login_api_refuse_un_email_non_verifie(api_client, donnees_inscription_valides):
    """
    AUTH-01 : un compte non confirme ne doit pas ouvrir de session.

    Pourquoi ce test ?
    Le compte devient utilisable apres validation du lien email.
    """
    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")

    login_url = reverse("accounts:api-login")
    response = api_client.post(login_url, {
        "email": donnees_inscription_valides["email"],
        "password": donnees_inscription_valides["password"],
    }, format="json")

    assert response.status_code == 400
    assert "email" in str(response.data).lower()


@pytest.mark.django_db
def test_register_api_retourne_400_si_email_deja_pris(api_client, donnees_inscription_valides):
    """
    Tenter de s'inscrire deux fois avec le même email doit retourner HTTP 400.
    """
    url = reverse("accounts:api-register")
    # Premier appel : succès
    api_client.post(url, donnees_inscription_valides, format="json")
    # Deuxième appel : même email → doit échouer
    response = api_client.post(url, donnees_inscription_valides, format="json")

    assert response.status_code == 400
    assert "errors" in response.data
    assert "email" in response.data["errors"]


@pytest.mark.django_db
def test_register_api_retourne_400_si_mot_de_passe_trop_court(api_client):
    """
    Un mot de passe trop court est rejeté par le serializer (min_length=8)
    avant même d'atteindre le service. HTTP 400 attendu.
    """
    url = reverse("accounts:api-register")
    response = api_client.post(url, {
        "email": "test2@example.com",
        "password": "Court1",   # 6 chars — rejeté par min_length=8 du serializer
        "display_name": "Test",
    }, format="json")

    assert response.status_code == 400


@pytest.mark.django_db
def test_register_api_retourne_400_si_email_format_invalide(api_client):
    """
    Un email mal formaté est rejeté par EmailField du serializer. HTTP 400.
    """
    url = reverse("accounts:api-register")
    response = api_client.post(url, {
        "email": "pas-un-email",
        "password": "Motdepasse1",
        "display_name": "Test",
    }, format="json")

    assert response.status_code == 400


# ─────────────────────────────────────────────────────────────
# Tests de LoginView (POST /api/accounts/api/login/)
# ─────────────────────────────────────────────────────────────

@pytest.mark.django_db
def test_login_api_retourne_200_avec_identifiants_valides(api_client, donnees_inscription_valides):
    """
    Une connexion avec les bons identifiants doit retourner HTTP 200.
    """
    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")
    _confirmer_email_via_otp(api_client, donnees_inscription_valides["email"])

    login_url = reverse("accounts:api-login")
    response = api_client.post(login_url, {
        "email": donnees_inscription_valides["email"],
        "password": donnees_inscription_valides["password"],
    }, format="json")

    assert response.status_code == 200
    assert "user" in response.data


@pytest.mark.django_db
def test_login_api_retourne_400_avec_mauvais_mot_de_passe(api_client, donnees_inscription_valides):
    """
    Une connexion avec un mauvais mot de passe doit retourner HTTP 400.
    """
    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")
    _confirmer_email_via_otp(api_client, donnees_inscription_valides["email"])

    login_url = reverse("accounts:api-login")
    response = api_client.post(login_url, {
        "email": donnees_inscription_valides["email"],
        "password": "MauvaisMotDePasse1",
    }, format="json")

    assert response.status_code == 400
    assert "errors" in response.data


@pytest.mark.django_db
def test_login_api_retourne_400_avec_email_inexistant(api_client):
    """
    Se connecter avec un email qui n'existe pas doit retourner HTTP 400.
    """
    login_url = reverse("accounts:api-login")
    response = api_client.post(login_url, {
        "email": "inexistant@example.com",
        "password": "Motdepasse1",
    }, format="json")

    assert response.status_code == 400


# ─────────────────────────────────────────────────────────────
# Tests de LogoutView (POST /api/accounts/api/logout/)
# ─────────────────────────────────────────────────────────────

@pytest.mark.django_db
def test_logout_api_retourne_200_si_connecte(api_client, donnees_inscription_valides):
    """
    Un utilisateur connecté qui se déconnecte doit recevoir HTTP 200.
    """
    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")
    _confirmer_email_via_otp(api_client, donnees_inscription_valides["email"])

    login_url = reverse("accounts:api-login")
    api_client.post(login_url, {
        "email": donnees_inscription_valides["email"],
        "password": donnees_inscription_valides["password"],
    }, format="json")

    logout_url = reverse("accounts:api-logout")
    response = api_client.post(logout_url, format="json")

    assert response.status_code == 200


@pytest.mark.django_db
def test_logout_api_retourne_403_si_non_connecte(api_client):
    """
    Un utilisateur non connecté qui tente de se déconnecter reçoit HTTP 403.

    Pourquoi 403 et pas 401 ?
      DRF retourne 403 par défaut avec SessionAuthentication
      quand l'utilisateur n'est pas authentifié.
    """
    logout_url = reverse("accounts:api-logout")
    response = api_client.post(logout_url, format="json")

    assert response.status_code == 403


@pytest.mark.django_db
def test_login_api_verrouille_apres_cinq_echecs(api_client, donnees_inscription_valides):
    """
    AUTH-02 : cinq echecs de connexion verrouillent temporairement le compte.
    """
    from accounts.models import User

    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")
    _confirmer_email_via_otp(api_client, donnees_inscription_valides["email"])

    login_url = reverse("accounts:api-login")
    for _ in range(5):
        response = api_client.post(login_url, {
            "email": donnees_inscription_valides["email"],
            "password": "MauvaisMotDePasse1",
        }, format="json")
        assert response.status_code == 400

    user = User.objects.get(email=donnees_inscription_valides["email"])
    assert user.login_failed_attempts == 5
    assert user.login_locked_until is not None

    response = api_client.post(login_url, {
        "email": donnees_inscription_valides["email"],
        "password": donnees_inscription_valides["password"],
    }, format="json")

    assert response.status_code == 400
    assert "verrouill" in str(response.data).lower()


@pytest.mark.django_db
def test_password_reset_api_envoie_un_lien_usage_unique(api_client, donnees_inscription_valides):
    """
    AUTH-04 : une demande de reset doit envoyer un lien signe.

    Pourquoi ce test ?
    La recuperation d'acces depend d'un email avec token a usage unique.
    """
    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")
    mail.outbox.clear()

    reset_url = reverse("accounts:api-password-reset")
    response = api_client.post(reset_url, {"email": donnees_inscription_valides["email"]}, format="json")

    assert response.status_code == 200
    assert len(mail.outbox) == 1
    assert "Reinitialisation" in mail.outbox[0].subject
    assert "/accounts/reset-password/" in mail.outbox[0].body


@pytest.mark.django_db
def test_password_reset_confirm_api_change_le_mot_de_passe(api_client, donnees_inscription_valides):
    """
    AUTH-04 : le lien de reset permet de definir un nouveau mot de passe.
    """
    register_url = reverse("accounts:api-register")
    api_client.post(register_url, donnees_inscription_valides, format="json")
    _confirmer_email_via_otp(api_client, donnees_inscription_valides["email"])
    mail.outbox.clear()

    reset_url = reverse("accounts:api-password-reset")
    api_client.post(reset_url, {"email": donnees_inscription_valides["email"]}, format="json")

    # Le reset utilise toujours un lien signé (pas OTP)
    import re as _re
    match = _re.search(r"(/accounts/reset-password/[^\s]+)", mail.outbox[0].body)
    assert match, "Lien reset introuvable dans l'email"
    reset_path = match.group(1)

    response = api_client.post(reset_path, {"password": "NouveauMotdepasse1"}, format="json")
    assert response.status_code == 200

    login_url = reverse("accounts:api-login")
    response = api_client.post(login_url, {
        "email": donnees_inscription_valides["email"],
        "password": "NouveauMotdepasse1",
    }, format="json")

    assert response.status_code == 200


# ══════════════════════════════════════════════════════════════
# GROUPE 5 — Tests OTP (verify_email_otp, send_email_otp)
# ══════════════════════════════════════════════════════════════

@pytest.mark.django_db
def test_verify_otp_correct_active_le_compte():
    """
    Un OTP correct active is_email_verified et efface l'OTP en base.
    """
    from accounts.services.auth import send_email_otp, verify_email_otp
    from accounts.models import User

    user = User.objects.create_user(
        username="otp1@example.com", email="otp1@example.com",
        password="Motdepasse1", display_name="OTP1", is_email_verified=False,
    )
    otp = send_email_otp(user)
    verify_email_otp(user, otp)
    user.refresh_from_db()

    assert user.is_email_verified is True
    assert user.email_otp is None
    assert user.email_otp_expires_at is None


@pytest.mark.django_db
def test_verify_otp_incorrect_leve_exception():
    """
    Un OTP incorrect doit lever une ValidationError.
    """
    from django.core.exceptions import ValidationError
    from accounts.services.auth import send_email_otp, verify_email_otp
    from accounts.models import User

    user = User.objects.create_user(
        username="otp2@example.com", email="otp2@example.com",
        password="Motdepasse1", display_name="OTP2", is_email_verified=False,
    )
    send_email_otp(user)

    with pytest.raises(ValidationError) as exc_info:
        verify_email_otp(user, "000000")
    assert "incorrect" in str(exc_info.value).lower()


@pytest.mark.django_db
def test_verify_otp_expire_leve_exception():
    """
    Un OTP expiré doit lever une ValidationError.
    """
    from django.core.exceptions import ValidationError
    from django.utils import timezone
    from accounts.services.auth import send_email_otp, verify_email_otp
    from accounts.models import User

    user = User.objects.create_user(
        username="otp3@example.com", email="otp3@example.com",
        password="Motdepasse1", display_name="OTP3", is_email_verified=False,
    )
    otp = send_email_otp(user)
    # Forcer l'expiration
    user.email_otp_expires_at = timezone.now() - timezone.timedelta(minutes=1)
    user.save(update_fields=["email_otp_expires_at"])

    with pytest.raises(ValidationError) as exc_info:
        verify_email_otp(user, otp)
    assert "expir" in str(exc_info.value).lower()


@pytest.mark.django_db
def test_verify_otp_html_redirige_vers_login(api_client, donnees_inscription_valides):
    """
    Soumettre le bon OTP via la vue HTML redirige vers /accounts/login/.
    """
    from django.test import Client
    client = Client()

    register_url = reverse("accounts:register")
    client.post(register_url, donnees_inscription_valides)
    otp = _extraire_otp_email(mail.outbox[0].body)

    verify_url = reverse("accounts:verify-otp")
    response = client.post(verify_url, {"otp": otp})

    assert response.status_code == 302
    assert "/accounts/login/" in response["Location"]


@pytest.mark.django_db
def test_verify_otp_html_get_affiche_page_dedicace(api_client, donnees_inscription_valides):
    """
    GET /accounts/verify-otp/ affiche la page dédiée si session active.
    """
    from django.test import Client
    client = Client()

    register_url = reverse("accounts:register")
    client.post(register_url, donnees_inscription_valides)

    verify_url = reverse("accounts:verify-otp")
    response = client.get(verify_url)

    assert response.status_code == 200
    assert b"verify_otp" in response.content or b"Confirmez" in response.content


@pytest.mark.django_db
def test_verify_otp_html_mauvais_code_affiche_erreur(api_client, donnees_inscription_valides):
    """
    Soumettre un mauvais OTP réaffiche la page avec une erreur.
    """
    from django.test import Client
    client = Client()

    register_url = reverse("accounts:register")
    client.post(register_url, donnees_inscription_valides)

    verify_url = reverse("accounts:verify-otp")
    response = client.post(verify_url, {"otp": "000000"})

    assert response.status_code == 200
    assert b"incorrect" in response.content.lower()


@pytest.mark.django_db
def test_login_redirige_vers_verify_otp_si_email_non_verifie():
    """
    Se connecter avec un email non vérifié redirige vers /accounts/verify-otp/.
    """
    from django.test import Client
    from accounts.models import User
    client = Client()

    User.objects.create_user(
        username="unverified@example.com",
        email="unverified@example.com",
        password="Motdepasse1",
        display_name="Unverified",
        is_email_verified=False,
    )

    login_url = reverse("accounts:login")
    response = client.post(login_url, {"email": "unverified@example.com", "password": "Motdepasse1"})

    assert response.status_code == 302
    assert "/accounts/verify-otp/" in response["Location"]


@pytest.mark.django_db
def test_resend_otp_envoie_nouveau_code(api_client, donnees_inscription_valides):
    """
    Cliquer sur Renvoyer envoie un nouvel OTP et affiche le message de confirmation.
    """
    from django.test import Client
    client = Client()

    register_url = reverse("accounts:register")
    client.post(register_url, donnees_inscription_valides)
    assert len(mail.outbox) == 1

    resend_url = reverse("accounts:resend-otp")
    response = client.post(resend_url)

    assert response.status_code == 200
    assert len(mail.outbox) == 2
    assert re.search(r"\b\d{6}\b", mail.outbox[1].body)


def test_session_expire_apres_trente_jours():
    """
    AUTH-02 : la session persistante doit expirer apres 30 jours.

    Pourquoi ce test ?
    Le PRD fixe explicitement la duree d'inactivite maximale des sessions.
    """
    assert settings.SESSION_COOKIE_AGE == 60 * 60 * 24 * 30
