"""Tests TDD V2.0 : confidentialité active, présence formatée, @handle et i18n (langue)."""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from accounts.services.privacy import (
    can_exchange_read_receipts,
    can_see_avatar,
    can_see_last_seen,
    can_see_online,
    format_presence_label,
)
from accounts.services.profile import update_profile, update_settings
from chat.services.conversation import get_or_create_direct_conversation
from core.enums import AvailabilityStatus, LanguageChoice, PrivacyLevel


@pytest.fixture
def privacy_users(db):
    alice = User.objects.create_user(
        username="p_alice@ex.com",
        email="p_alice@ex.com",
        password="MotDePasse1",
        display_name="Alice Privacy",
        is_email_verified=True,
        is_online=True,
        last_seen_at=timezone.now(),
    )
    bob = User.objects.create_user(
        username="p_bob@ex.com",
        email="p_bob@ex.com",
        password="MotDePasse1",
        display_name="Bob Contact",
        is_email_verified=True,
    )
    stranger = User.objects.create_user(
        username="p_stranger@ex.com",
        email="p_stranger@ex.com",
        password="MotDePasse1",
        display_name="Stranger",
        is_email_verified=True,
    )
    get_or_create_direct_conversation(alice, bob)
    return alice, bob, stranger


def test_confidentialite_presence_et_avatar_selon_reglages(privacy_users):
    """Respecte strictement everyone / contacts / nobody pour last_seen, online et avatar."""
    alice, bob, stranger = privacy_users

    # Défaut : last_seen & online = contacts ; avatar = everyone
    assert can_see_online(bob, alice) is True
    assert can_see_online(stranger, alice) is False
    assert can_see_avatar(stranger, alice) is True

    update_settings(
        alice,
        privacy_last_seen=PrivacyLevel.NOBODY,
        privacy_online=PrivacyLevel.NOBODY,
        privacy_avatar=PrivacyLevel.CONTACTS,
    )
    alice.refresh_from_db()
    assert can_see_online(bob, alice) is False
    assert can_see_last_seen(bob, alice) is False
    assert can_see_avatar(bob, alice) is True
    assert can_see_avatar(stranger, alice) is False
    assert format_presence_label(bob, alice) == ""


def test_format_presence_en_ligne_et_vu_a_heure(privacy_users):
    """Affiche 'En ligne' ou 'Vu aujourd'hui à HH:MM' / 'Vu hier à HH:MM' si autorisé."""
    alice, bob, _ = privacy_users
    assert format_presence_label(bob, alice) == "En ligne"

    alice.is_online = False
    alice.last_seen_at = timezone.now()
    alice.save(update_fields=["is_online", "last_seen_at"])
    assert "Vu aujourd'hui à" in format_presence_label(bob, alice)

    alice.last_seen_at = timezone.now() - timedelta(days=1)
    alice.save(update_fields=["last_seen_at"])
    assert "Vu hier à" in format_presence_label(bob, alice)


def test_reciprocite_accuses_de_lecture(privacy_users):
    """Si l'un des deux désactive read_receipts_enabled, la lecture n'est plus partagée."""
    alice, bob, _ = privacy_users
    assert can_exchange_read_receipts(alice, bob) is True

    update_settings(bob, read_receipts_enabled=False)
    assert can_exchange_read_receipts(alice, bob) is False
    assert can_exchange_read_receipts(bob, alice) is False


def test_handle_public_disponibilite_et_langue_middleware(privacy_users):
    """Valide @handle unique, statut de disponibilité et activation de la langue en HTTP."""
    alice, bob, _ = privacy_users
    update_profile(
        alice,
        handle="@Alice_Dev",
        availability_status=AvailabilityStatus.BUSY,
        status_message="En réunion",
    )
    alice.refresh_from_db()
    assert alice.handle == "alice_dev"
    assert alice.availability_status == AvailabilityStatus.BUSY
    assert alice.status_message == "En réunion"

    with pytest.raises(ValidationError):
        update_profile(bob, handle="alice_dev")

    with pytest.raises(ValidationError):
        update_profile(bob, handle="a!")

    update_settings(alice, language=LanguageChoice.EN)
    client = Client()
    client.force_login(alice)
    res = client.get(reverse("accounts:settings"))
    assert res.status_code == 200
    assert res["Content-Language"] == "en"
    assert 'lang="en"' in res.content.decode()
