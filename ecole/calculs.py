"""Moyennes et absences. Toutes les moyennes sont pondérées par les coefficients."""
from collections import defaultdict

from .models import Note, Presence


def ponderee(couples):
    """Moyenne de (valeur, coefficient), ou None sans aucune note."""
    couples = [(float(v), c) for v, c in couples if v is not None]
    total = sum(c for _, c in couples)
    return sum(v * c for v, c in couples) / total if total else None


def simple(valeurs):
    return ponderee((v, 1) for v in valeurs)


def moyennes_par_matiere(matieres):
    """{matiere_id: {eleve_id: moyenne}} en une seule requête."""
    notes = defaultdict(lambda: defaultdict(list))
    for matiere, eleve, valeur, coef in Note.objects.filter(evaluation__matiere__in=matieres).values_list(
        "evaluation__matiere_id", "eleve_id", "valeur", "evaluation__coefficient"
    ):
        notes[matiere][eleve].append((valeur, coef))
    return {m: {e: ponderee(n) for e, n in eleves.items()} for m, eleves in notes.items()}


def moyennes_generales(matieres):
    """{eleve_id: moyenne générale}, chaque matière comptant selon son coefficient."""
    matieres = list(matieres)
    par_matiere = moyennes_par_matiere(matieres)
    couples = defaultdict(list)
    for m in matieres:
        for eleve, moyenne in par_matiere.get(m.id, {}).items():
            couples[eleve].append((moyenne, m.coefficient))
    return {e: ponderee(c) for e, c in couples.items()}


def heures_absence(presences):
    return sum(p.seance.heures for p in presences if p.statut == Presence.Statut.ABSENT)
