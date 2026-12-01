"""Tests du profil utilisateur (service, upload avatar sécurisé, API et HTML)."""

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from accounts.models import User
from accounts.services.profile import update_profile

VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture
def alice(db):
    return User.objects.create_user(
        username="alice@example.com",
        email="alice@example.com",
        password="MotDePasse1",
        display_name="Alice Dupont",
        is_email_verified=True,
    )


def test_update_profile_nom_et_bio(alice):
    updated = update_profile(alice, display_name="Alice Martin", bio="Bonjour RinoChat")
    updated.refresh_from_db()
    assert updated.display_name == "Alice Martin"
    assert updated.bio == "Bonjour RinoChat"


def test_update_profile_refuse_bio_trop_longue(alice):
    with pytest.raises(ValidationError):
        update_profile(alice, bio="x" * 140)


def test_update_profile_avatar_png_valide(alice, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    avatar = SimpleUploadedFile("photo.png", VALID_PNG_BYTES, content_type="image/png")
    updated = update_profile(alice, avatar_file=avatar)
    assert updated.avatar_url is not None
    assert "avatars/" in updated.avatar_url
    assert updated.avatar_url.endswith(".png")


def test_update_profile_refuse_svg_interdit(alice):
    bad = SimpleUploadedFile("hack.svg", b"<svg onload=alert(1)></svg>", content_type="image/svg+xml")
    with pytest.raises(ValidationError):
        update_profile(alice, avatar_file=bad)


def test_profile_api_get_et_patch(alice):
    client = Client()
    client.force_login(alice)
    res_get = client.get(reverse("accounts:api-profile"))
    assert res_get.status_code == 200
    assert res_get.json()["initials"] == "AD"

    res_patch = client.patch(
        reverse("accounts:api-profile"),
        data={"display_name": "Alice Pro", "bio": "Ma bio"},
        content_type="application/json",
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["display_name"] == "Alice Pro"


def test_profile_page_html_get_et_post(alice):
    client = Client()
    client.force_login(alice)
    assert client.get(reverse("accounts:profile")).status_code == 200
    res = client.post(reverse("accounts:profile"), {"display_name": "Alice Web", "bio": "Bio web"})
    assert res.status_code == 302
    alice.refresh_from_db()
    assert alice.display_name == "Alice Web"
