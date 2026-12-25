from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ecole.models import Academie, Utilisateur


class Command(BaseCommand):
    help = "Crée une académie et son premier compte d'administration."

    def add_arguments(self, parser):
        parser.add_argument("nom")
        parser.add_argument("identifiant")

    @transaction.atomic
    def handle(self, *args, nom, identifiant, **options):
        if Utilisateur.objects.filter(username=identifiant).exists():
            raise CommandError("Cet identifiant existe déjà.")
        mot_de_passe = getpass("Mot de passe : ")
        try:
            validate_password(mot_de_passe)
        except ValidationError as erreur:
            raise CommandError(" ".join(erreur.messages)) from erreur
        Utilisateur.objects.create_user(
            identifiant, password=mot_de_passe, role=Utilisateur.Role.ADMIN, academie=Academie.objects.create(nom=nom)
        )
        self.stdout.write(self.style.SUCCESS(f"Académie « {nom} » créée."))
