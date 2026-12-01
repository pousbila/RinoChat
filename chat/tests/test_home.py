"""Tests de l'interface chat : sidebar minimaliste (pas de header) sur la page d'accueil."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import User


@pytest.fixture
def utilisateur_connecte(db):
    """Utilisateur vérifié déjà connecté dans le client de test."""
    user = User.objects.create_user(
        username="alice@example.com",
        email="alice@example.com",
        password="MotDePasse1",
        display_name="Alice Dupont",
        is_email_verified=True,
    )
    client = Client()
    client.force_login(user)
    return client, user


def test_accueil_chat_redirige_si_non_connecte(client):
    """Un visiteur anonyme ne doit pas voir l'accueil du chat."""
    response = client.get(reverse("chat-home"))
    assert response.status_code == 302


def test_accueil_chat_affiche_la_sidebar(utilisateur_connecte):
    """La sidebar minimaliste est présente avec ses 4 entrées de navigation."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    assert "data-rc-sidebar" in html
    for libelle in ("Chats", "Statuts", "Appels", "Groupes"):
        assert libelle in html


def test_accueil_chat_sans_header(utilisateur_connecte):
    """La navbar (header) n'est plus affichée sur l'accueil du chat."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    assert 'class="navbar' not in html


def test_sidebar_profil_en_bas_avec_initiale(utilisateur_connecte):
    """Le profil (initiale du nom) est dans la sidebar avec le menu de déconnexion."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    assert "data-rc-profile" in html
    assert reverse("accounts:logout") in html


def test_sidebar_marque_chats_comme_actif(utilisateur_connecte):
    """L'entrée « Chats » est marquée active sur l'accueil du chat."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    assert 'aria-current="page"' in html
