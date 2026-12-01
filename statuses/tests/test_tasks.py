"""Tests des tâches Celery d'expiration des statuts (24h) et d'anonymisation des vues (7j)."""

from datetime import timedelta

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from accounts.models import User
from chat.services.conversation import get_or_create_direct_conversation
from core.enums import StatusType
from statuses.models import Status, StatusView
from statuses.services.status import create_status, record_status_view
from statuses.tasks import cleanup_status_views, expire_statuses

VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_expire_statuses_supprime_statuts_expires_et_fichier(db, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    u = User.objects.create_user(username="ts1@ex.com", email="ts1@ex.com", password="MotDePasse1", display_name="Task U", is_email_verified=True)
    img = SimpleUploadedFile("old.png", VALID_PNG, content_type="image/png")
    st_expired = create_status(u, status_type=StatusType.IMAGE, media_file=img)
    st_active = create_status(u, status_type=StatusType.TEXT, content="Encore actif")

    Status.objects.filter(pk=st_expired.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    media_path = st_expired.media_storage_path
    assert default_storage.exists(media_path)

    deleted = expire_statuses()
    assert deleted == 1
    assert not Status.objects.filter(pk=st_expired.pk).exists()
    assert Status.objects.filter(pk=st_active.pk).exists()
    assert not default_storage.exists(media_path)


def test_cleanup_status_views_anonymise_apres_sept_jours(db):
    author = User.objects.create_user(username="tv1@ex.com", email="tv1@ex.com", password="MotDePasse1", display_name="TV One", is_email_verified=True)
    viewer = User.objects.create_user(username="tv2@ex.com", email="tv2@ex.com", password="MotDePasse1", display_name="TV Two", is_email_verified=True)
    get_or_create_direct_conversation(author, viewer)

    st = create_status(author, status_type=StatusType.TEXT, content="Statut test")
    view = record_status_view(st, viewer)
    StatusView.objects.filter(pk=view.pk).update(viewed_at=timezone.now() - timedelta(days=8))

    anonymized = cleanup_status_views()
    assert anonymized == 1
    view.refresh_from_db()
    assert view.viewer is None
