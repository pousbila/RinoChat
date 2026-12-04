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


def test_badges_non_lus_sidebar_et_dernier_message_dans_liste_chats(utilisateur_connecte):
    """Les messages non lus sont comptés sur les icônes et le dernier message s'affiche dans la liste."""
    from chat.services.conversation import get_or_create_direct_conversation
    from chat.services.message import send_message

    client, alice = utilisateur_connecte
    bob = User.objects.create_user(
        username="bob_u@example.com", email="bob_u@example.com", password="MotDePasse1", display_name="Bob Unread", is_email_verified=True
    )
    charlie = User.objects.create_user(
        username="charlie_u@example.com", email="charlie_u@example.com", password="MotDePasse1", display_name="Charlie Unread", is_email_verified=True
    )
    conv_bob = get_or_create_direct_conversation(alice, bob)
    conv_charlie = get_or_create_direct_conversation(alice, charlie)

    send_message(conv_bob, bob, content="Ancien message de Bob")
    send_message(conv_bob, bob, content="Dernier message de Bob")
    send_message(conv_charlie, charlie, content="Salut Alice")

    # Alice ouvre la conversation avec Charlie : Bob garde ses 2 messages non lus
    html = client.get(f"{reverse('chat-home')}?c={conv_charlie.id}").content.decode()
    assert "Dernier message de Bob" in html
    assert "data-conv-unread" in html
    assert "data-rc-unread-chats" in html


def test_actions_rapides_chat_sourdine_blocage_et_mobile(utilisateur_connecte):
    """Vérifie le bouton retour mobile, la sourdine et le blocage rapide depuis /chat/."""
    from chat.services.conversation import get_or_create_direct_conversation
    from moderation.services.blocking import is_blocked_between

    client, alice = utilisateur_connecte
    bob = User.objects.create_user(
        username="bob_act@example.com", email="bob_act@example.com", password="MotDePasse1", display_name="Bob Action", is_email_verified=True
    )
    conv = get_or_create_direct_conversation(alice, bob)

    # Ouverture explicite (?c=) active la vue mobile plein écran + menu actions rapides
    html = client.get(f"{reverse('chat-home')}?c={conv.id}").content.decode()
    assert 'aria-label="Retour aux chats"' in html
    assert "data-rc-conv-actions" in html

    # Sourdine 8h
    res_mute = client.post(reverse("chat-home"), {"action": "mute", "conversation_id": str(conv.id), "duration": "8h"})
    assert res_mute.status_code == 302
    assert "🔇" in client.get(f"{reverse('chat-home')}?c={conv.id}").content.decode()

    # Blocage rapide 1-to-1
    res_block = client.post(reverse("chat-home"), {"action": "block_peer", "conversation_id": str(conv.id)})
    assert res_block.status_code == 302
    assert is_blocked_between(alice, bob) is True


def test_sidebar_marque_chats_comme_actif(utilisateur_connecte):
    """L'entrée « Chats » est marquée active sur l'accueil du chat."""
    client, _ = utilisateur_connecte
    html = client.get(reverse("chat-home")).content.decode()
    assert 'aria-current="page"' in html
