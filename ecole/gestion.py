"""Pages d'administration : une même mécanique de liste, d'ajout, de modification et de suppression."""
from dataclasses import dataclass, field

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, ProtectedError, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from . import calculs, forms
from .acces import admin_requis
from .models import Classe, College, Departement, Eleve, Enseignant, Matiere, Presence, Salle, Seance


@dataclass
class Section:
    modele: type
    form: type
    pluriel: str
    ajouter: str
    colonnes: list  # (titre, fonction)
    recherche: list
    relations: list = field(default_factory=list)


def _nom_court(objet, defaut="Non assigné"):
    return objet or defaut


SECTIONS = {
    "colleges": Section(
        College, forms.CollegeForm, "Établissements", "Ajouter un collège",
        [("Nom", str), ("Adresse", lambda c: c.adresse), ("Téléphone", lambda c: c.telephone)], ["nom", "adresse"],
    ),
    "departements": Section(
        Departement, forms.DepartementForm, "Départements", "Ajouter un département",
        [("Nom", lambda d: d.nom), ("Collège", lambda d: d.college), ("Responsable", lambda d: _nom_court(d.responsable))],
        ["nom", "college__nom"], ["college", "responsable__utilisateur"],
    ),
    "classes": Section(
        Classe, forms.ClasseForm, "Classes", "Ajouter une classe",
        [("Classe", lambda c: c.nom), ("Collège", lambda c: c.college), ("Élèves", lambda c: c.eleves.count())],
        ["nom", "college__nom"], ["college"],
    ),
    "salles": Section(
        Salle, forms.SalleForm, "Salles", "Ajouter une salle",
        [("Salle", lambda s: s.numero), ("Collège", lambda s: s.college), ("Places", lambda s: s.capacite)],
        ["numero", "college__nom"], ["college"],
    ),
    "matieres": Section(
        Matiere, forms.MatiereForm, "Matières", "Ajouter une matière",
        [("Matière", lambda m: m.libelle), ("Classe", lambda m: m.classe.nom), ("Enseignant", lambda m: _nom_court(m.enseignant)),
         ("Coefficient", lambda m: m.coefficient)],
        ["libelle", "classe__nom", "enseignant__utilisateur__last_name"], ["classe", "enseignant__utilisateur"],
    ),
    "enseignants": Section(
        Enseignant, forms.EnseignantForm, "Enseignants", "Ajouter un enseignant",
        [("Nom", lambda e: f"{e.utilisateur.last_name} {e.utilisateur.first_name}"), ("Département", lambda e: e.departement.nom), ("Collège", lambda e: e.departement.college),
         ("Identifiant", lambda e: e.utilisateur.username)],
        ["utilisateur__first_name", "utilisateur__last_name", "departement__nom"], ["utilisateur", "departement__college"],
    ),
    "eleves": Section(
        Eleve, forms.EleveForm, "Élèves", "Ajouter un élève",
        [("Nom", str), ("Classe", lambda e: e.classe.nom), ("Collège", lambda e: e.classe.college),
         ("Identifiant", lambda e: e.utilisateur.username)],
        ["utilisateur__first_name", "utilisateur__last_name", "classe__nom"], ["utilisateur", "classe__college"],
    ),
    "seances": Section(
        Seance, forms.SeanceForm, "Emploi du temps", "Ajouter une séance",
        [("Matière", lambda s: s.matiere), ("Jour", lambda s: s.get_jour_display()),
         ("Horaire", lambda s: f"{s.debut:%H:%M} à {s.fin:%H:%M}"), ("Salle", lambda s: s.salle.numero),
         ("Enseignant", lambda s: _nom_court(s.matiere.enseignant))],
        ["matiere__libelle", "matiere__classe__nom", "salle__numero", "matiere__enseignant__utilisateur__last_name"],
        ["matiere__classe", "matiere__enseignant__utilisateur", "salle"],
    ),
}


def section_ou_404(cle):
    if cle not in SECTIONS:
        raise Http404
    return SECTIONS[cle]


@admin_requis
def tableau_de_bord(request):
    academie = request.user.academie
    ici = lambda modele: forms.de_l_academie(modele, academie)  # noqa: E731
    colleges = list(ici(College).annotate(n_classes=Count("classes", distinct=True)))
    for c in colleges:
        c.moyenne = calculs.simple(calculs.moyennes_generales(Matiere.objects.filter(classe__college=c)).values())
        c.effectif = Eleve.objects.filter(classe__college=c).count()
    absents = (
        ici(Eleve)
        .annotate(n=Count("presences", filter=Q(presences__statut=Presence.Statut.ABSENT, presences__justifiee=False)))
        .filter(n__gte=2)
        .select_related("utilisateur", "classe")
        .order_by("-n")[:6]
    )
    return render(
        request,
        "ecole/admin/accueil.html",
        {
            "colleges": colleges,
            "comptes": [
                ("eleves", "élèves", ici(Eleve).count()),
                ("enseignants", "enseignants", ici(Enseignant).count()),
                ("classes", "classes", ici(Classe).count()),
                ("matieres", "matières", ici(Matiere).count()),
            ],
            "sans_enseignant": ici(Matiere).filter(enseignant=None).select_related("classe"),
            "sans_seance": ici(Matiere).filter(seances=None).select_related("classe"),
            "sans_responsable": ici(Departement).filter(responsable=None).select_related("college"),
            "absents": absents,
        },
    )


@admin_requis
def liste(request, section):
    s = section_ou_404(section)
    objets = forms.de_l_academie(s.modele, request.user.academie).select_related(*s.relations)
    q = request.GET.get("q", "").strip()
    for mot in q.split():
        filtre = Q()
        for chemin in s.recherche:
            filtre |= Q(**{f"{chemin}__icontains": mot})
        objets = objets.filter(filtre)
    page = Paginator(objets, 25).get_page(request.GET.get("page"))
    lignes = [{"pk": o.pk, "cases": [(titre, f(o)) for titre, f in s.colonnes]} for o in page]
    return render(request, "ecole/admin/liste.html", {"s": s, "section": section, "page": page, "lignes": lignes, "q": q})


@admin_requis
def editer(request, section, pk=None):
    s = section_ou_404(section)
    academie = request.user.academie
    objet = get_object_or_404(forms.de_l_academie(s.modele, academie), pk=pk) if pk else None
    form = s.form(request.POST or None, instance=objet, academie=academie)
    if request.method == "POST" and form.is_valid():
        enregistre = form.save()
        mot_de_passe = getattr(form, "mot_de_passe", None)
        if mot_de_passe:
            # Affiché une seule fois : seul le hachage est conservé.
            return render(
                request, "ecole/admin/compte_cree.html",
                {"personne": enregistre, "mot_de_passe": mot_de_passe, "section": section},
            )
        messages.success(request, "Modification enregistrée." if pk else "Ajout enregistré.")
        return redirect("gestion_liste", section)
    return render(
        request,
        "ecole/formulaire.html",
        {"form": form, "titre": f"Modifier : {objet}" if pk else s.ajouter, "bouton": "Enregistrer"},
    )


@admin_requis
def supprimer(request, section, pk):
    s = section_ou_404(section)
    objet = get_object_or_404(forms.de_l_academie(s.modele, request.user.academie), pk=pk)
    if request.method == "POST":
        try:
            # Une personne et son compte disparaissent ensemble.
            (objet.utilisateur if hasattr(objet, "utilisateur") else objet).delete()
        except ProtectedError as erreur:
            lies = sorted({str(o._meta.verbose_name) for o in erreur.protected_objects})
            messages.error(request, f"Suppression impossible : {objet} est encore utilisé ({', '.join(lies)}).")
        else:
            messages.success(request, "Suppression faite.")
        return redirect("gestion_liste", section)
    detail = "Ses notes et ses absences seront aussi supprimées." if s.modele is Eleve else ""
    if s.modele is Matiere:
        detail = "Ses séances, évaluations, notes et cours seront aussi supprimés."
    return render(request, "ecole/confirmer.html", {"objet": objet, "detail": detail})
