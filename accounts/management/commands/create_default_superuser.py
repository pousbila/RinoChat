"""Commande de gestion idempotente pour créer le superadmin par défaut depuis .env."""

import os

from django.contrib.auth.models import BaseUserManager
from django.core.management.base import BaseCommand

from accounts.models import User


class Command(BaseCommand):
    """Crée un superutilisateur par défaut si absent et si les variables .env sont définies."""

    help = "Crée le superadmin par défaut depuis DJANGO_SUPERUSER_EMAIL et DJANGO_SUPERUSER_PASSWORD."

    def handle(self, *args, **options):
        raw_email = os.getenv("DJANGO_SUPERUSER_EMAIL", "").strip()
        password = os.getenv("DJANGO_SUPERUSER_PASSWORD", "")
        display_name = os.getenv("DJANGO_SUPERUSER_DISPLAY_NAME", "Admin RinoChat").strip() or "Admin RinoChat"

        if not raw_email or not password:
            self.stdout.write("Variables DJANGO_SUPERUSER_EMAIL/PASSWORD non définies — ignoré.")
            return

        email = BaseUserManager.normalize_email(raw_email)

        if User.objects.filter(email=email).exists():
            self.stdout.write(f"Superadmin déjà existant : {email}")
            return

        User.objects.create_superuser(
            username=email,
            email=email,
            password=password,
            display_name=display_name,
            is_email_verified=True,
        )
        self.stdout.write(self.style.SUCCESS(f"Superadmin créé : {email}"))
