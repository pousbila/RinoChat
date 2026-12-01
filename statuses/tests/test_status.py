"""Tests des statuts éphémères 24h, visibilité contacts, masquage et vues."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from accounts.models import User
from chat.services.conversation import get_or_create_direct_conversation
from core.enums import StatusType
from core.exceptions import DomainError, PermissionDeniedError
from moderation.services.blocking import block_user
from statuses.services.status import (
    create_status,
    hide_statuses_from_contact,
    list_status_viewers,
    list_visible_statuses,
    record_status_view,
)

VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture
def status_users(db):
    author = User.objects.create_user(username="sa@ex.com", email="sa@ex.com", password="MotDePasse1", display_name="Author S", is_email_verified=True)
    contact = User.objects.create_user(username="sc@ex.com", email="sc@ex.com", password="MotDePasse1", display_name="Contact S", is_email_verified=True)
    stranger = User.objects.create_user(username="ss@ex.com", email="ss@ex.com", password="MotDePasse1", display_name="Stranger S", is_email_verified=True)
    get_or_create_direct_conversation(author, contact)
    return author, contact, stranger


def test_publication_visibilite_vues_et_masquage(status_users, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    author, contact, stranger = status_users

    st = create_status(author, status_type=StatusType.TEXT, content="Belle journée !")
    assert st in list_visible_statuses(contact)
    assert st not in list_visible_statuses(stranger)

    # Vue par un contact autorisé
    record_status_view(st, contact)
    assert list_status_viewers(st, author).count() == 1

    # Un non-auteur ne peut pas voir la liste des viewers
    with pytest.raises(PermissionDeniedError):
        list_status_viewers(st, contact)

    # Un étranger ne peut pas voir le statut
    with pytest.raises(PermissionDeniedError):
        record_status_view(st, stranger)

    # Masquage d'un contact
    hide_statuses_from_contact(contact, author)
    assert st not in list_visible_statuses(contact)

    # Statut image valide + limite texte
    img = SimpleUploadedFile("story.png", VALID_PNG, content_type="image/png")
    st_img = create_status(author, status_type=StatusType.IMAGE, media_file=img)
    assert st_img.media_url is not None

    with pytest.raises(DomainError):
        create_status(author, status_type=StatusType.TEXT, content="x" * 701)


def test_statuts_bloques_invisibles_et_vues_api_html(status_users):
    author, contact, _ = status_users
    st = create_status(author, status_type=StatusType.TEXT, content="Coucou")
    block_user(author, contact)
    assert st not in list_visible_statuses(contact)

    client = Client()
    client.force_login(author)
    res_api = client.post(
        reverse("statuses:status-list"),
        data={"type": "text", "content": "Statut API"},
        content_type="application/json",
    )
    assert res_api.status_code == 201
    assert client.get(reverse("statuses:status-feed")).status_code == 200
