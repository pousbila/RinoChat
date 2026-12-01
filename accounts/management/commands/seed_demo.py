"""Commande de seeding idempotente : crée des utilisateurs et données de démo RinoChat."""

from django.core.management.base import BaseCommand

from accounts.models import User
from chat.services.conversation import get_or_create_direct_conversation
from chat.services.group import create_group
from chat.services.message import send_message
from communities.models import Community
from communities.services.community import create_community, join_community
from core.enums import CommunityCategory, CommunityVisibility, StatusType
from statuses.models import Status
from statuses.services.status import create_status

DEMO_PASSWORD = "DemoRinoChat1"

DEMO_USERS = [
    ("alice@rinochat.local", "Alice Dupont", "Passionnée de design et de produits web."),
    ("karim@rinochat.local", "Karim Ouédraogo", "Développeur backend Django & temps réel."),
    ("fatima@rinochat.local", "Fatima Traoré", "Product manager · Ouagadougou."),
    ("moussa@rinochat.local", "Moussa Koné", "Fan de musique et de tech."),
]


class Command(BaseCommand):
    """Peuple la base locale avec des utilisateurs vérifiés, conversations, groupes, communautés et statuts."""

    help = "Crée des utilisateurs et données de démonstration (idempotent)."

    def handle(self, *args, **options):
        created_users: list[User] = []
        for email, display_name, bio in DEMO_USERS:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": email,
                    "display_name": display_name,
                    "bio": bio,
                    "is_email_verified": True,
                    "is_active": True,
                    "is_online": True,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
                self.stdout.write(self.style.SUCCESS(f"Utilisateur créé : {display_name} ({email})"))
            else:
                self.stdout.write(f"Utilisateur existant : {display_name} ({email})")
            created_users.append(user)

        alice, karim, fatima, moussa = created_users
        admin_user = User.objects.filter(is_superuser=True, is_active=True).first()

        # Conversations directes avec le superadmin (s'il existe)
        if admin_user:
            conv_alice = get_or_create_direct_conversation(admin_user, alice)
            if not conv_alice.messages.exists():
                send_message(conv_alice, alice, content="Salut ! Bienvenue sur RinoChat, tu as vu le nouveau thème cyan ?")
                send_message(conv_alice, admin_user, content="Oui, c'est super net ! On teste le temps réel maintenant.")

            conv_karim = get_or_create_direct_conversation(admin_user, karim)
            if not conv_karim.messages.exists():
                send_message(conv_karim, karim, content="Hey ! Les WebSockets et les statuts 24h sont prêts à tester.")

            # Groupe privé d'équipe
            if not admin_user.created_conversations.filter(name="Équipe RinoChat").exists():
                grp = create_group(admin_user, name="Équipe RinoChat", member_ids=[alice.id, karim.id, fatima.id])
                send_message(grp, alice, content="Bienvenue dans le groupe privé de l'équipe !")

        # Communauté publique
        if not Community.objects.filter(name="Tech & Dev Afrique").exists():
            comm = create_community(
                karim,
                name="Tech & Dev Afrique",
                description="Échanges autour de Django, Python, web et produits numériques.",
                category=CommunityCategory.TECH,
                visibility=CommunityVisibility.PUBLIC,
            )
            join_community(comm, alice)
            join_community(comm, moussa)
            if admin_user:
                join_community(comm, admin_user)
            send_message(comm.conversation, karim, content="Bienvenue dans la communauté Tech & Dev Afrique !")

        # Statuts 24h d'exemple (si aucun statut actif)
        if not Status.objects.filter(user=alice).exists():
            create_status(
                alice,
                status_type=StatusType.TEXT,
                content="Premier statut sur RinoChat ! Le design cyan est super propre.",
                background_color="#0089A3",
            )
            create_status(
                alice,
                status_type=StatusType.TEXT,
                content="Deuxième story : cliquez à droite ou à gauche pour naviguer comme sur WhatsApp.",
                background_color="#0A161A",
            )
        if not Status.objects.filter(user=karim).exists():
            create_status(
                karim,
                status_type=StatusType.TEXT,
                content="En plein test du chat temps réel WebSocket sur RinoChat !",
                background_color="#00A8C6",
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed terminé ! Mot de passe des comptes démo : {DEMO_PASSWORD}"
            )
        )
