"""Mixin de modèle abstrait avec UUID PK et horodatage automatique."""

import uuid

from django.db import models


class TimestampedModel(models.Model):
    """Fournit id (UUID), created_at et updated_at."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
