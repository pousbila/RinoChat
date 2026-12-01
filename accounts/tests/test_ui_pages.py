"""Tests UI des pages d'authentification : logo de marque et loader d'attente."""

from django.urls import reverse


def test_login_affiche_le_logo_a_la_place_du_r(client):
    """Le carré avec la lettre « R » est remplacé par le logo SVG approuvé."""
    html = client.get(reverse("accounts:login")).content.decode()
    assert "img/logo.svg" in html
    assert ">R</span>" not in html


def test_register_affiche_le_logo_a_la_place_du_r(client):
    html = client.get(reverse("accounts:register")).content.decode()
    assert "img/logo.svg" in html
    assert ">R</span>" not in html


def test_loader_present_sur_les_pages_auth(client):
    """Le loader animé est inclus dans toutes les pages (retour utilisateur au submit)."""
    for nom in ("accounts:login", "accounts:register", "accounts:password_reset"):
        html = client.get(reverse(nom)).content.decode()
        assert "data-rc-loader" in html
        assert 'role="status"' in html


def test_loader_charge_le_script_utils(client):
    html = client.get(reverse("accounts:login")).content.decode()
    assert "js/utils.js" in html


def test_login_affiche_le_lien_mot_de_passe_oublie(client):
    """La page de connexion propose un lien vers la réinitialisation du mot de passe."""
    html = client.get(reverse("accounts:login")).content.decode()
    assert reverse("accounts:password_reset") in html
    assert "Mot de passe oublié" in html
