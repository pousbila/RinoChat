"""Tests du module moderation (blocage/déblocage cross-domaines, API et HTML)."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import User
from core.exceptions import DomainError
from moderation.services.blocking import (
    block_user,
    get_blocked_user_ids,
    is_blocked_between,
    unblock_user,
)


@pytest.fixture
def users_pair(db):
    u1 = User.objects.create_user(username="u1@ex.com", email="u1@ex.com", password="MotDePasse1", display_name="User One", is_email_verified=True)
    u2 = User.objects.create_user(username="u2@ex.com", email="u2@ex.com", password="MotDePasse1", display_name="User Two", is_email_verified=True)
    return u1, u2


def test_block_unblock_et_auto_blocage_interdit(users_pair):
    u1, u2 = users_pair
    with pytest.raises(DomainError):
        block_user(u1, u1)

    block_user(u1, u2)
    block_user(u1, u2)  # Idempotent
    assert is_blocked_between(u1, u2) is True
    assert is_blocked_between(u2, u1) is True
    assert u2.id in get_blocked_user_ids(u1)

    assert unblock_user(u1, u2) is True
    assert is_blocked_between(u1, u2) is False


def test_moderation_api_et_page_html(users_pair):
    u1, u2 = users_pair
    client = Client()
    client.force_login(u1)

    res_post = client.post(
        reverse("moderation:block-list"),
        data={"user_id": str(u2.id)},
        content_type="application/json",
    )
    assert res_post.status_code == 201

    res_list = client.get(reverse("moderation:block-list"))
    assert res_list.status_code == 200
    assert len(res_list.json()) == 1

    res_html = client.get(reverse("moderation:blocked-users-page"))
    assert res_html.status_code == 200
    assert "User Two" in res_html.content.decode()

    res_del = client.delete(reverse("moderation:unblock", kwargs={"user_id": u2.id}))
    assert res_del.status_code == 204
    assert is_blocked_between(u1, u2) is False
