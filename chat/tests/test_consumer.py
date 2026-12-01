"""Tests async WebSocket du ChatConsumer via WebsocketCommunicator."""

import pytest
from channels.db import database_sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth.models import AnonymousUser

from accounts.models import User
from chat.routing import websocket_urlpatterns
from chat.services.conversation import get_or_create_direct_conversation


def _make_communicator(conversation_id, user):
    app = URLRouter(websocket_urlpatterns)
    comm = WebsocketCommunicator(app, f"/ws/chat/{conversation_id}/")
    comm.scope["user"] = user
    return comm


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_websocket_refuse_anonyme_et_non_membre():
    a = await database_sync_to_async(User.objects.create_user)(
        username="ws1@ex.com", email="ws1@ex.com", password="MotDePasse1", display_name="WS One", is_email_verified=True
    )
    b = await database_sync_to_async(User.objects.create_user)(
        username="ws2@ex.com", email="ws2@ex.com", password="MotDePasse1", display_name="WS Two", is_email_verified=True
    )
    c = await database_sync_to_async(User.objects.create_user)(
        username="ws3@ex.com", email="ws3@ex.com", password="MotDePasse1", display_name="WS Three", is_email_verified=True
    )
    conv = await database_sync_to_async(get_or_create_direct_conversation)(a, b)

    anon_comm = _make_communicator(conv.id, AnonymousUser())
    connected, _ = await anon_comm.connect()
    assert connected is False

    outsider_comm = _make_communicator(conv.id, c)
    connected, _ = await outsider_comm.connect()
    assert connected is False


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_websocket_echange_messages_et_typing_en_temps_reel():
    a = await database_sync_to_async(User.objects.create_user)(
        username="ws4@ex.com", email="ws4@ex.com", password="MotDePasse1", display_name="WS Four", is_email_verified=True
    )
    b = await database_sync_to_async(User.objects.create_user)(
        username="ws5@ex.com", email="ws5@ex.com", password="MotDePasse1", display_name="WS Five", is_email_verified=True
    )
    conv = await database_sync_to_async(get_or_create_direct_conversation)(a, b)

    comm_a = _make_communicator(conv.id, a)
    comm_b = _make_communicator(conv.id, b)
    assert (await comm_a.connect())[0] is True
    assert (await comm_b.connect())[0] is True

    await comm_a.send_json_to({"type": "typing.start", "payload": {}})
    typing_evt = await comm_b.receive_json_from()
    assert typing_evt["type"] == "typing.start"
    assert typing_evt["sender_id"] == str(a.id)
    await comm_a.receive_json_from()

    await comm_a.send_json_to({"type": "message.new", "payload": {"content": "Hello Live!"}})
    msg_evt = await comm_b.receive_json_from()
    assert msg_evt["type"] == "message.new"
    assert msg_evt["payload"]["content"] == "Hello Live!"

    await comm_a.disconnect()
    await comm_b.disconnect()
