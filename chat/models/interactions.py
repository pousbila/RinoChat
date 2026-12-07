"""Modèles d'interactions riches V2 : réactions, favoris, rappels, sondages, appels et approbations."""

import uuid

from django.conf import settings
from django.db import models

from core.enums import CallStatus, CallType, JoinRequestStatus


class MessageReaction(models.Model):
    """Réaction emoji d'un utilisateur sur un message."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey("chat.Message", on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="message_reactions")
    emoji = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_message_reaction"
        constraints = [
            models.UniqueConstraint(fields=["message", "user", "emoji"], name="unique_msg_user_emoji"),
        ]


class MessageHiddenForUser(models.Model):
    """Suppression locale d'un message ('Supprimer pour moi')."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey("chat.Message", on_delete=models.CASCADE, related_name="hidden_for")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="hidden_messages")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_message_hidden"
        constraints = [
            models.UniqueConstraint(fields=["message", "user"], name="unique_hidden_msg_user"),
        ]


class StarredMessage(models.Model):
    """Message marqué comme favori / étoilé par un utilisateur."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey("chat.Message", on_delete=models.CASCADE, related_name="stars")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="starred_messages")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_starred_message"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["message", "user"], name="unique_starred_msg_user"),
        ]


class MessageReminder(models.Model):
    """Rappel programmé sur un message (traité par Celery)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey("chat.Message", on_delete=models.CASCADE, related_name="reminders")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="message_reminders")
    remind_at = models.DateTimeField()
    note = models.CharField(max_length=160, blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_message_reminder"
        ordering = ["remind_at"]


class Poll(models.Model):
    """Sondage interactif dans un groupe ou une communauté."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey("chat.Conversation", on_delete=models.CASCADE, related_name="polls")
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_polls")
    question = models.CharField(max_length=255)
    allows_multiple = models.BooleanField(default=False)
    is_anonymous = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_poll"
        ordering = ["-created_at"]


class PollOption(models.Model):
    """Option de réponse d'un sondage."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="options")
    text = models.CharField(max_length=120)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "chat_poll_option"
        ordering = ["order", "id"]


class PollVote(models.Model):
    """Vote d'un utilisateur pour une option de sondage."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="votes")
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="poll_votes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_poll_vote"
        constraints = [
            models.UniqueConstraint(fields=["option", "user"], name="unique_poll_option_user_vote"),
        ]


class CallSession(models.Model):
    """Appel audio, vidéo ou salon vocal (Huddle) WebRTC."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey("chat.Conversation", on_delete=models.CASCADE, related_name="calls")
    initiator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="initiated_calls")
    call_type = models.CharField(max_length=16, choices=CallType.choices, default=CallType.AUDIO)
    status = models.CharField(max_length=16, choices=CallStatus.choices, default=CallStatus.RINGING)
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="call_sessions")
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "chat_call_session"
        ordering = ["-started_at"]


class GroupJoinRequest(models.Model):
    """Demande d'approbation pour rejoindre un groupe privé via lien d'invitation."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey("chat.Conversation", on_delete=models.CASCADE, related_name="join_requests")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_join_requests")
    status = models.CharField(max_length=16, choices=JoinRequestStatus.choices, default=JoinRequestStatus.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_join_requests",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_group_join_request"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["conversation", "user"], name="unique_group_join_request"),
        ]
