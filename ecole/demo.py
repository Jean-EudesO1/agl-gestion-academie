"""Mode démonstration : chaque visiteur reçoit sa propre académie fictive, effacée après 24 heures."""
import random
from datetime import time, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .forms import base_identifiant
from .models import (
    Academie, Classe, College, Cours, Departement, Eleve, Enseignant, Evaluation, Matiere, Note, Presence, Salle,
    Seance, Utilisateur,
)

CLE_SESSION = "academie_demo"
DUREE = timedelta(hours=24)
Role = Utilisateur.Role

ENSEIGNANTS = [
    # prénom, nom, département, indice
    ("Mariam", "Koné", "Sciences", 420),
    ("Paul", "Ehui", "Sciences", 380),
    ("Clarisse", "Gnahoré", "Lettres et langues", 450),
    ("Issouf", "Sangaré", "Lettres et langues", 360),
    ("Rachelle", "Dago", "Sciences de la nature", 400),
]
ELEVES = {
    "4e A": [("Aminata", "Cissé"), ("Boris", "Kacou"), ("Désirée", "Lath"), ("Hamed", "Fofana"), ("Inès", "Assi"),
             ("Kevin", "Zadi"), ("Prisca", "Tanoh"), ("Souleymane", "Diarra")],
    "3e B": [("Abou", "Touré"), ("Carine", "Bédi"), ("Emmanuel", "Kobenan"), ("Fanta", "Doumbia"),
             ("Jules", "Amani"), ("Nadège", "Séry"), ("Rokia", "Coulibaly"), ("Wilfried", "Aka")],
    "6e C": [("Aïcha", "Bakayoko"), ("Cédric", "Yapi"), ("Estelle", "Gbagbi"), ("Moussa", "Keïta"),
             ("Olivia", "N'Dri"), ("Yves", "Loukou")],
}
# classe, libellé, département, enseignant (rang), coefficient, séances (jour, début, fin, salle)
MATIERES = [
    ("4e A", "Mathématiques", "Sciences", 0, 4, [(0, 8, 10, "B12"), (3, 10, 12, "B12")]),
    ("4e A", "Physique-chimie", "Sciences", 1, 3, [(1, 8, 10, "Labo 1")]),
    ("4e A", "Français", "Lettres et langues", 2, 4, [(1, 10, 12, "A03"), (4, 8, 10, "A03")]),
    ("4e A", "Anglais", "Lettres et langues", 3, 2, [(2, 8, 10, "A03")]),
    ("3e B", "Mathématiques", "Sciences", 0, 4, [(0, 10, 12, "B12"), (4, 10, 12, "B12")]),
    ("3e B", "Physique-chimie", "Sciences", 1, 3, [(3, 8, 10, "Labo 1")]),
    ("3e B", "Français", "Lettres et langues", 2, 4, [(0, 8, 10, "A03"), (2, 10, 12, "A03")]),
    ("3e B", "Anglais", "Lettres et langues", 3, 2, [(1, 14, 16, "A03")]),
    ("6e C", "Sciences de la vie et de la Terre", "Sciences de la nature", 4, 3, [(0, 8, 10, "Salle 2"), (2, 14, 16, "Salle 2")]),
    ("6e C", "Informatique", "Sciences de la nature", None, 2, []),
]
COURS = [
    ("Mathématiques", "COURS", "Le théorème de Pythagore", "Dans un triangle rectangle, le carré de l'hypoténuse est égal à la somme des carrés des deux autres côtés.\n\nÀ retenir : on l'utilise pour calculer une longueur quand on connaît les deux autres."),
    ("Mathématiques", "EXERCICE", "Calculer des longueurs", "1. Un triangle rectangle a deux côtés de 6 cm et 8 cm. Calcule l'hypoténuse.\n2. Une échelle de 5 m est posée contre un mur, à 3 m du pied. À quelle hauteur arrive-t-elle ?"),
    ("Physique-chimie", "COURS", "Les circuits électriques", "Un circuit fermé laisse passer le courant. En série, les lampes sont sur la même boucle ; en dérivation, chacune a sa propre boucle."),
    ("Français", "EXERCICE", "Écrire un portrait", "Décris une personne de ton quartier en vingt lignes. Commence par ce qu'on remarque d'abord, puis parle de son caractère."),
    ("Anglais", "COURS", "Past simple", "We use the past simple for finished actions.\n\nI walked to school yesterday. She went to Bouaké last week."),
]


def purger():
    vieilles = Academie.objects.filter(demo=True, cree_le__lt=timezone.now() - DUREE)
    nombre = vieilles.count()
    for academie in vieilles:
        supprimer(academie)
    return nombre


@transaction.atomic
def supprimer(academie):
    """Supprime dans l'ordre des dépendances protégées."""
    ici = {"classe__college__academie": academie}
    Matiere.objects.filter(**ici).delete()
    Departement.objects.filter(college__academie=academie).update(responsable=None)
    Utilisateur.objects.filter(academie=academie).delete()
    for modele in (Classe, Salle, Departement):
        modele.objects.filter(college__academie=academie).delete()
    academie.delete()


def academie_du_visiteur(request):
    purger()
    academie = Academie.objects.filter(pk=request.session.get(CLE_SESSION), demo=True).first()
    if not academie:
        academie = creer()
        request.session[CLE_SESSION] = academie.pk
    return academie


def compte(academie, role):
    """Le compte présenté : la première personne de chaque rôle."""
    return Utilisateur.objects.filter(academie=academie, role=role).order_by("id").first()


@transaction.atomic
def creer():
    hasard = random.Random(7)
    aujourdhui = timezone.localdate()
    academie = Academie.objects.create(nom="Académie des Lagunes", demo=True)

    def utilisateur(prenom, nom, role):
        # Aucun mot de passe utilisable : on entre seulement par les boutons de démonstration.
        return Utilisateur.objects.create(
            username=f"{base_identifiant(prenom, nom)}.{academie.pk}", first_name=prenom, last_name=nom,
            role=role, academie=academie, password="!", telephone=f"07 00 00 00 {hasard.randint(10, 99)}",
            email=f"{role.lower()}{hasard.randint(100, 999)}@exemple.ci",
        )

    utilisateur("Solange", "Kra", Role.ADMIN)
    lagune = College.objects.create(academie=academie, nom="Collège de la Lagune", adresse="Abidjan", telephone="27 00 00 00 01")
    palmiers = College.objects.create(academie=academie, nom="Collège des Palmiers", adresse="Grand-Bassam", telephone="27 00 00 00 02")
    departements = {
        n: Departement.objects.create(college=c, nom=n)
        for n, c in (("Sciences", lagune), ("Lettres et langues", lagune), ("Sciences de la nature", palmiers))
    }
    salles = {
        n: Salle.objects.create(college=c, numero=n, capacite=cap)
        for n, c, cap in (("A03", lagune, 40), ("B12", lagune, 45), ("Labo 1", lagune, 24), ("Salle 2", palmiers, 35))
    }
    enseignants = [
        Enseignant.objects.create(
            utilisateur=utilisateur(p, n, Role.ENSEIGNANT), departement=departements[d], indice=i,
            date_prise_fonction=aujourdhui - timedelta(days=hasard.randint(400, 4000)),
        )
        for p, n, d, i in ENSEIGNANTS
    ]
    for rang, nom in ((0, "Sciences"), (2, "Lettres et langues")):
        departements[nom].responsable = enseignants[rang]
        departements[nom].save()

    classes, eleves = {}, {}
    for nom, membres in ELEVES.items():
        classes[nom] = Classe.objects.create(college=palmiers if nom == "6e C" else lagune, nom=nom)
        eleves[nom] = [
            Eleve.objects.create(
                utilisateur=utilisateur(p, n, Role.ELEVE), classe=classes[nom], annee_entree=aujourdhui.year - 1
            )
            for p, n in membres
        ]
    niveau = {e.pk: hasard.gauss(12, 2.6) for membres in eleves.values() for e in membres}

    notes, presences = [], []
    for classe, libelle, dep, prof, coef, seances in MATIERES:
        m = Matiere.objects.create(
            libelle=libelle, classe=classes[classe], departement=departements[dep], coefficient=coef,
            enseignant=None if prof is None else enseignants[prof],
        )
        if not seances:
            continue
        for titre, jours, c in (("Interrogation 1", 38, 1), ("Devoir 1", 24, 2), ("Interrogation 2", 9, 1)):
            ev = Evaluation.objects.create(matiere=m, titre=titre, date=aujourdhui - timedelta(days=jours), coefficient=c)
            for e in eleves[classe]:
                if hasard.random() > 0.04:
                    valeur = min(20, max(2, round((niveau[e.pk] + hasard.gauss(0, 2)) * 2) / 2))
                    notes.append(Note(evaluation=ev, eleve=e, valeur=valeur))
        for jour, debut, fin, salle in seances:
            s = Seance.objects.create(matiere=m, salle=salles[salle], jour=jour, debut=time(debut), fin=time(fin))
            derniere = aujourdhui - timedelta(days=(aujourdhui.weekday() - jour) % 7 or 7)
            for semaine in range(3):
                for e in eleves[classe]:
                    tirage = hasard.random()
                    statut = "ABSENT" if tirage < 0.07 else "RETARD" if tirage < 0.11 else "PRESENT"
                    presences.append(
                        Presence(seance=s, eleve=e, date=derniere - timedelta(weeks=semaine), statut=statut,
                                 justifiee=statut == "ABSENT" and hasard.random() < 0.5)
                    )
        for i, (matiere, type_, titre, contenu) in enumerate(COURS):
            if matiere == libelle:
                Cours.objects.create(
                    matiere=m, type=type_, titre=titre, contenu=contenu,
                    publie_le=timezone.now() - timedelta(days=2 + 3 * i),
                    a_rendre_le=aujourdhui + timedelta(days=5 + i) if type_ == "EXERCICE" else None,
                )
    Note.objects.bulk_create(notes)
    Presence.objects.bulk_create(presences)
    return academie


def active():
    return settings.MODE_DEMO
