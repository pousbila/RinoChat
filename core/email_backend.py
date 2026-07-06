"""Backend email dev : écrit tous les emails dans un seul fichier horodaté."""

import os
from datetime import datetime

from django.core.mail.backends.base import BaseEmailBackend


class SingleFileEmailBackend(BaseEmailBackend):
    """Écrit tous les emails dans un seul fichier log avec séparateur horodaté."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.conf import settings
        path = getattr(settings, "EMAIL_FILE_PATH", "/tmp/django-emails.log")
        os.makedirs(path, exist_ok=True)
        self._filepath = os.path.join(path, "emails.log")

    def send_messages(self, email_messages):
        count = 0
        with open(self._filepath, "a", encoding="utf-8") as f:
            for msg in email_messages:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(f"\n{'='*60}\n")
                f.write(f"Date    : {timestamp}\n")
                f.write(f"De      : {msg.from_email}\n")
                f.write(f"À       : {', '.join(msg.to)}\n")
                f.write(f"Sujet   : {msg.subject}\n")
                f.write(f"{'─'*60}\n")
                f.write(msg.body)
                f.write("\n")
                count += 1
        return count
