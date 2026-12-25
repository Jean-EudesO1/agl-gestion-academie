from django.conf import settings
from django.urls import reverse

from .models import Utilisateur

MENUS = {
    Utilisateur.Role.ADMIN: [
        ("Accueil", "accueil", None), ("Classes", "gestion_liste", "classes"), ("Élèves", "gestion_liste", "eleves"),
        ("Enseignants", "gestion_liste", "enseignants"), ("Matières", "gestion_liste", "matieres"),
        ("Emploi du temps", "gestion_liste", "seances"), ("Établissements", "gestion_liste", "colleges"),
        ("Départements", "gestion_liste", "departements"), ("Salles", "gestion_liste", "salles"),
    ],
    Utilisateur.Role.ENSEIGNANT: [("Accueil", "accueil", None), ("Emploi du temps", "emploi_du_temps", None)],
    Utilisateur.Role.ELEVE: [
        ("Accueil", "accueil", None), ("Mes notes", "eleve_notes", None), ("Emploi du temps", "emploi_du_temps", None),
        ("Cours et exercices", "eleve_cours", None), ("Mes absences", "eleve_absences", None),
    ],
}


def agl(request):
    menu = []
    u = getattr(request, "user", None)
    if u and u.is_authenticated and u.academie_id:
        entrees = list(MENUS.get(u.role, []))
        if u.role == u.Role.ENSEIGNANT and hasattr(u, "enseignant") and hasattr(u.enseignant, "departement_dirige"):
            entrees.append(("Mon département", "mon_departement", None))
        for libelle, nom, section in entrees:
            adresse = reverse(nom, args=[section] if section else None)
            actif = request.path == adresse or (section and request.path.startswith(adresse))
            menu.append({"libelle": libelle, "adresse": adresse, "actif": actif})
    return {"MODE_DEMO": settings.MODE_DEMO, "menu": menu}
