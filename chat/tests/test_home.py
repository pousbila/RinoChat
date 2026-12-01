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
    """Le profil affiche les initiales (nom + prénom) dans la sidebar avec le menu de déconnexion."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    assert "data-rc-profile" in html
    assert "AD" in html
    assert reverse("accounts:logout") in html


def test_user_initials_nom_et_prenom(db):
    """User.initials retourne les deux initiales pour prénom + nom, sinon une lettre."""
    u1 = User(email="arnaud@example.com", display_name="Arnaud Zoungrana")
    u2 = User(email="alice@example.com", display_name="Alice")
    u3 = User(email="bob@example.com", display_name="")
    assert u1.initials == "AZ"
    assert u2.initials == "A"
    assert u3.initials == "B"


def test_header_chats_contient_menu_vertical_et_icone_nouveau_chat(utilisateur_connecte):
    """L'en-tête Chats contient le menu 3 points verticaux précédant l'icône nouvelle conversation."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    pos_menu = html.find("data-rc-chats-menu")
    pos_new = html.find('aria-label="Nouvelle conversation"')
    assert pos_menu != -1
    assert pos_new != -1
    assert pos_menu < pos_new
    assert 'name="recipient_email"' in html


def test_nouvelle_conversation_par_email(utilisateur_connecte):
    """On peut démarrer une conversation 1-to-1 directement avec l'adresse email du destinataire."""
    client, alice = utilisateur_connecte
    karim = User.objects.create_user(
        username="karim@example.com",
        email="karim@example.com",
        password="MotDePasse1",
        display_name="Karim Test",
        is_email_verified=True,
    )
    res = client.post(reverse("chat-home"), {"action": "start_direct", "recipient_email": karim.email})
    assert res.status_code == 302
    assert "/chat/?c=" in res["Location"]


def test_sidebar_marque_chats_comme_actif(utilisateur_connecte):
    """L'entrée « Chats » est marquée active sur l'accueil du chat."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    assert 'aria-current="page"' in html
