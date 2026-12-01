"""Tests des paramètres utilisateur, suppression de compte, LastSeen et /health/."""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User, UserSettings
from accounts.services.account_deletion import finalize_due_account_deletions, request_account_deletion
from accounts.services.profile import get_user_settings, update_settings
from accounts.tasks import process_account_deletion


@pytest.fixture
def bob(db):
    return User.objects.create_user(
        username="bob@example.com",
        email="bob@example.com",
        password="MotDePasse1",
        display_name="Bob Laurent",
        is_email_verified=True,
    )


def test_user_settings_cree_automatiquement_par_signal(bob):
    assert UserSettings.objects.filter(user=bob).exists()
    settings_obj = get_user_settings(bob)
    assert settings_obj.font_family == "inter"
    assert settings_obj.theme == "light"


def test_update_settings_valides_et_invalide(bob):
    updated = update_settings(bob, theme="dark", font_family="nunito", notify_sound=False)
    assert updated.theme == "dark"
    assert updated.font_family == "nunito"
    assert updated.notify_sound is False

    with pytest.raises(ValidationError):
        update_settings(bob, font_family="comic_sans")


def test_settings_api_et_page_html(bob):
    client = Client()
    client.force_login(bob)
    res_get = client.get(reverse("accounts:api-settings"))
    assert res_get.status_code == 200

    res_patch = client.patch(
        reverse("accounts:api-settings"),
        data={"theme": "dark", "privacy_last_seen": "nobody"},
        content_type="application/json",
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["theme"] == "dark"

    res_html = client.get(reverse("accounts:settings"))
    assert res_html.status_code == 200
    assert 'data-theme="dark"' in res_html.content.decode()


def test_request_and_finalize_account_deletion(bob):
    with pytest.raises(ValidationError):
        request_account_deletion(bob, "MauvaisPass1")

    request_account_deletion(bob, "MotDePasse1")
    bob.refresh_from_db()
    assert bob.is_active is False
    assert bob.deletion_requested_at is not None

    # Avant 30 jours : rien n'est anonymisé
    assert finalize_due_account_deletions() == 0

    # Après 31 jours : la tâche Celery anonymise le compte
    User.objects.filter(pk=bob.pk).update(deletion_requested_at=timezone.now() - timedelta(days=31))
    assert process_account_deletion() == 1
    bob.refresh_from_db()
    assert bob.display_name == "Utilisateur supprimé"
    assert bob.email.endswith("@deleted.rinochat.local")


def test_account_deletion_api_et_health_endpoint(bob):
    client = Client()
    assert client.get(reverse("health")).status_code == 200

    client.force_login(bob)
    client.get(reverse("accounts:profile"))
    bob.refresh_from_db()
    assert bob.last_seen_at is not None

    res = client.post(
        reverse("accounts:api-delete-account"),
        data={"password": "MotDePasse1"},
        content_type="application/json",
    )
    assert res.status_code == 200
    bob.refresh_from_db()
    assert bob.is_active is False
