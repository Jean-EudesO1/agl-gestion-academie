from django.core.management.base import BaseCommand

from ecole.demo import purger


class Command(BaseCommand):
    help = "Efface les académies de démonstration de plus de 24 heures."

    def handle(self, *args, **options):
        self.stdout.write(f"{purger()} académie(s) effacée(s).")
