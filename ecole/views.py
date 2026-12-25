from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from . import calculs, demo
from .acces import Role, eleve_requis, enseignant_requis
from .forms import CoursForm, EvaluationForm
from .gestion import tableau_de_bord as accueil_admin
from .models import Cours, Evaluation, Matiere, Note, Presence, Seance


# ---- Compte ----


@require_POST
def entrer_demo(request, role):
    if not settings.MODE_DEMO or role not in Role.values:
        raise Http404
    academie = demo.academie_du_visiteur(request)
    login(request, demo.compte(academie, role), backend="django.contrib.auth.backends.ModelBackend")
    # Changer d'utilisateur vide la session : on y remet l'académie du visiteur.
    request.session[demo.CLE_SESSION] = academie.pk
    return redirect("accueil")


@require_POST
def quitter(request):
    academie = request.session.get(demo.CLE_SESSION)
    logout(request)
    if academie and settings.MODE_DEMO:
        request.session[demo.CLE_SESSION] = academie
    return redirect("connexion")


@login_required
def accueil(request):
    vue = {Role.ADMIN: accueil_admin, Role.ENSEIGNANT: accueil_enseignant, Role.ELEVE: accueil_eleve}
    return vue[request.user.role](request)


@login_required
def profil(request):
    form = None
    if not settings.MODE_DEMO:
        form = PasswordChangeForm(request.user, request.POST or None)
        if request.method == "POST" and form.is_valid():
            update_session_auth_hash(request, form.save())
            messages.success(request, "Mot de passe modifié.")
            return redirect("profil")
    return render(request, "ecole/profil.html", {"form": form})


# ---- Emploi du temps, commun aux enseignants et aux élèves ----


def grille(seances):
    """Colore chaque matière et range les séances par jour."""
    seances = list(seances)
    teintes = {}
    for s in seances:
        s.teinte = teintes.setdefault(s.matiere.libelle, len(teintes) % 6)
    samedi = any(s.jour == Seance.Jour.SAMEDI for s in seances)
    return [
        {"valeur": j.value, "libelle": j.label, "seances": [s for s in seances if s.jour == j]}
        for j in Seance.Jour
        if samedi or j != Seance.Jour.SAMEDI
    ]


def seances_de(utilisateur):
    seances = Seance.objects.select_related("matiere__classe", "matiere__enseignant__utilisateur", "salle")
    if utilisateur.role == Role.ENSEIGNANT:
        return seances.filter(matiere__enseignant__utilisateur=utilisateur)
    if utilisateur.role == Role.ELEVE:
        return seances.filter(matiere__classe__eleves__utilisateur=utilisateur)
    raise PermissionDenied


@login_required
def emploi_du_temps(request):
    seances = seances_de(request.user)
    return render(
        request,
        "ecole/emploi_du_temps.html",
        {
            "jours": grille(seances),
            "heures": range(7, 19),
            "total": sum(s.heures for s in seances),
            "aujourdhui": timezone.localdate().weekday(),
        },
    )


# ---- Enseignant ----


def ma_matiere(request, pk):
    return get_object_or_404(
        Matiere.objects.select_related("classe__college", "departement"), pk=pk, enseignant=request.user.enseignant
    )


@enseignant_requis
def accueil_enseignant(request):
    matieres = list(request.user.enseignant.matieres.select_related("classe__college"))
    par_matiere = calculs.moyennes_par_matiere(matieres)
    for m in matieres:
        m.moyenne = calculs.simple(par_matiere.get(m.id, {}).values())
        m.effectif = m.classe.eleves.count()
    aujourdhui = timezone.localdate()
    seances = seances_de(request.user).filter(jour=aujourdhui.weekday())
    faits = set(Presence.objects.filter(seance__in=seances, date=aujourdhui).values_list("seance_id", flat=True))
    return render(
        request,
        "ecole/enseignant/accueil.html",
        {"matieres": matieres, "seances": seances, "faits": faits, "aujourdhui": aujourdhui},
    )


def lire_note(texte):
    """None si la case est vide ; ValueError si ce n'est pas une note sur 20."""
    texte = texte.strip().replace(",", ".")
    if not texte:
        return None
    try:
        valeur = Decimal(texte)
    except InvalidOperation as erreur:
        raise ValueError from erreur
    if not valeur.is_finite() or not 0 <= valeur <= 20:
        raise ValueError
    return valeur.quantize(Decimal("0.01"))


@enseignant_requis
def carnet(request, pk):
    """Toutes les notes d'une classe dans un seul tableau."""
    matiere = ma_matiere(request, pk)
    evaluations = list(matiere.evaluations.all())
    eleves = list(matiere.classe.eleves.select_related("utilisateur"))
    existantes = {
        (n.evaluation_id, n.eleve_id): n.valeur for n in Note.objects.filter(evaluation__in=evaluations)
    }
    saisies, erreurs = {}, []
    if request.method == "POST":
        ecrire, effacer = [], []
        for ev in evaluations:
            for e in eleves:
                texte = request.POST.get(f"n_{ev.id}_{e.id}")
                if texte is None:
                    continue
                try:
                    valeur = lire_note(texte)
                except ValueError:
                    saisies[ev.id, e.id] = texte
                    erreurs.append(f"{e}, {ev.titre} : « {texte} » n'est pas une note entre 0 et 20.")
                    continue
                saisies[ev.id, e.id] = valeur
                if valeur is None:
                    effacer.append((ev.id, e.id))
                elif existantes.get((ev.id, e.id)) != valeur:
                    ecrire.append(Note(evaluation=ev, eleve=e, valeur=valeur))
        if not erreurs:
            with transaction.atomic():
                for ev_id, e_id in effacer:
                    if (ev_id, e_id) in existantes:
                        Note.objects.filter(evaluation_id=ev_id, eleve_id=e_id).delete()
                Note.objects.bulk_create(
                    ecrire, update_conflicts=True, unique_fields=["evaluation", "eleve"], update_fields=["valeur"]
                )
            messages.success(request, "Notes enregistrées.")
            return redirect("carnet", pk)
    moyennes = calculs.moyennes_par_matiere([matiere]).get(matiere.id, {})
    lignes = [
        {
            "eleve": e,
            "cases": [
                {
                    "nom": f"n_{ev.id}_{e.id}",
                    "evaluation": ev,
                    "valeur": saisies.get((ev.id, e.id), existantes.get((ev.id, e.id))),
                }
                for ev in evaluations
            ],
            "moyenne": moyennes.get(e.id),
        }
        for e in eleves
    ]
    return render(
        request,
        "ecole/enseignant/carnet.html",
        {
            "matiere": matiere, "onglet": "carnet", "evaluations": evaluations, "lignes": lignes, "erreurs": erreurs,
            "moyenne_classe": calculs.simple(moyennes.values()), "form": EvaluationForm(),
        },
        status=422 if erreurs else 200,
    )


@enseignant_requis
@require_POST
def evaluation_ajouter(request, pk):
    matiere = ma_matiere(request, pk)
    form = EvaluationForm(request.POST, instance=Evaluation(matiere=matiere))
    if form.is_valid():
        form.save()
        messages.success(request, "Évaluation ajoutée. Vous pouvez saisir les notes.")
    else:
        messages.error(request, " ".join(e for erreurs in form.errors.values() for e in erreurs))
    return redirect("carnet", pk)


@enseignant_requis
def evaluation_supprimer(request, pk, evaluation):
    ev = get_object_or_404(Evaluation, pk=evaluation, matiere=ma_matiere(request, pk))
    if request.method == "POST":
        ev.delete()
        messages.success(request, "Évaluation supprimée.")
        return redirect("carnet", pk)
    return render(
        request,
        "ecole/confirmer.html",
        {"objet": ev.titre, "detail": f"{ev.notes.count()} notes seront aussi supprimées.", "retour": ev.matiere},
    )


@enseignant_requis
def appel(request, pk):
    seance = get_object_or_404(
        Seance.objects.select_related("matiere__classe", "salle"), pk=pk, matiere__enseignant=request.user.enseignant
    )
    aujourdhui = timezone.localdate()
    derniere = aujourdhui - timedelta(days=(aujourdhui.weekday() - seance.jour) % 7)
    dates = [derniere - timedelta(weeks=i) for i in range(6)]
    jour = parse_date(request.GET.get("date", "")) if request.GET.get("date") else derniere
    if jour not in dates:
        raise Http404
    eleves = list(seance.matiere.classe.eleves.select_related("utilisateur"))
    connues = {p.eleve_id: p for p in seance.presences.filter(date=jour)}
    if request.method == "POST":
        with transaction.atomic():
            for e in eleves:
                statut = request.POST.get(f"p_{e.id}")
                if statut in Presence.Statut.values:
                    Presence.objects.update_or_create(
                        seance=seance, eleve=e, date=jour,
                        defaults={
                            "statut": statut,
                            "justifiee": statut != Presence.Statut.PRESENT and f"j_{e.id}" in request.POST,
                        },
                    )
        messages.success(request, "Appel enregistré.")
        return redirect(f"{request.path}?date={jour}")
    lignes = [
        {
            "eleve": e,
            "statut": connues[e.id].statut if e.id in connues else Presence.Statut.PRESENT,
            "justifiee": e.id in connues and connues[e.id].justifiee,
        }
        for e in eleves
    ]
    return render(
        request,
        "ecole/enseignant/appel.html",
        {
            "seance": seance, "matiere": seance.matiere, "jour": jour, "dates": dates, "lignes": lignes,
            "fait": bool(connues), "statuts": Presence.Statut.choices,
        },
    )


@enseignant_requis
def matiere_appels(request, pk):
    matiere = ma_matiere(request, pk)
    absences = (
        Presence.objects.filter(seance__matiere=matiere)
        .exclude(statut=Presence.Statut.PRESENT)
        .select_related("eleve__utilisateur", "seance")
    )
    return render(
        request,
        "ecole/enseignant/appels.html",
        {"matiere": matiere, "onglet": "appels", "seances": matiere.seances.select_related("salle"), "absences": absences},
    )


@enseignant_requis
def matiere_cours(request, pk):
    matiere = ma_matiere(request, pk)
    return render(request, "ecole/enseignant/cours.html", {"matiere": matiere, "onglet": "cours"})


@enseignant_requis
def cours_editer(request, pk, cours=None):
    matiere = ma_matiere(request, pk)
    instance = get_object_or_404(Cours, pk=cours, matiere=matiere) if cours else Cours(matiere=matiere)
    form = CoursForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Modification enregistrée." if cours else "Publié pour la classe.")
        return redirect("matiere_cours", pk)
    return render(
        request,
        "ecole/formulaire.html",
        {
            "form": form,
            "titre": "Modifier" if cours else "Publier un cours ou un exercice",
            "bouton": "Enregistrer" if cours else "Publier",
            "sous_titre": str(matiere),
        },
    )


@enseignant_requis
def cours_supprimer(request, pk, cours):
    c = get_object_or_404(Cours, pk=cours, matiere=ma_matiere(request, pk))
    if request.method == "POST":
        c.delete()
        messages.success(request, "Supprimé.")
        return redirect("matiere_cours", pk)
    return render(request, "ecole/confirmer.html", {"objet": c.titre, "detail": "Les élèves n'y auront plus accès."})


@enseignant_requis
def mon_departement(request):
    enseignant = request.user.enseignant
    if not hasattr(enseignant, "departement_dirige"):
        raise PermissionDenied
    departement = enseignant.departement_dirige
    matieres = list(departement.matieres.select_related("classe", "enseignant__utilisateur"))
    par_matiere = calculs.moyennes_par_matiere(matieres)
    toutes = []
    for m in matieres:
        valeurs = [v for v in par_matiere.get(m.id, {}).values() if v is not None]
        toutes += valeurs
        m.moyenne = calculs.simple(valeurs)
        m.reussite = round(100 * sum(v >= 10 for v in valeurs) / len(valeurs)) if valeurs else None
    return render(
        request,
        "ecole/enseignant/departement.html",
        {
            "departement": departement, "matieres": matieres, "moyenne": calculs.simple(toutes),
            "enseignants": departement.enseignants.select_related("utilisateur"),
        },
    )


# ---- Élève ----


def bulletin(eleve):
    matieres = list(eleve.classe.matieres.select_related("enseignant__utilisateur"))
    par_matiere = calculs.moyennes_par_matiere(matieres)
    notes = defaultdict(list)
    for n in eleve.notes.select_related("evaluation").order_by("evaluation__date"):
        notes[n.evaluation.matiere_id].append(n)
    for m in matieres:
        moyennes = par_matiere.get(m.id, {})
        m.moyenne = moyennes.get(eleve.id)
        m.moyenne_classe = calculs.simple(moyennes.values())
        m.mes_notes = notes[m.id]
    return matieres, calculs.ponderee((m.moyenne, m.coefficient) for m in matieres)


@eleve_requis
def accueil_eleve(request):
    eleve = request.user.eleve
    _, generale = bulletin(eleve)
    presences = eleve.presences.select_related("seance")
    aujourdhui = timezone.localdate()
    return render(
        request,
        "ecole/eleve/accueil.html",
        {
            "eleve": eleve,
            "generale": generale,
            "absences": calculs.heures_absence(presences),
            "notes": eleve.notes.select_related("evaluation__matiere").order_by("-evaluation__date", "-id")[:5],
            "devoirs": Cours.objects.filter(
                matiere__classe=eleve.classe, a_rendre_le__gte=aujourdhui
            ).select_related("matiere").order_by("a_rendre_le")[:5],
            "seances": seances_de(request.user).filter(jour=aujourdhui.weekday()),
            "aujourdhui": aujourdhui,
        },
    )


@eleve_requis
def eleve_notes(request):
    matieres, generale = bulletin(request.user.eleve)
    return render(
        request, "ecole/eleve/notes.html", {"eleve": request.user.eleve, "matieres": matieres, "generale": generale}
    )


@eleve_requis
def eleve_absences(request):
    presences = list(request.user.eleve.presences.select_related("seance__matiere"))
    manques = [p for p in presences if p.statut != Presence.Statut.PRESENT]
    return render(
        request,
        "ecole/eleve/absences.html",
        {
            "manques": manques,
            "total": calculs.heures_absence(presences),
            "injustifiees": calculs.heures_absence(p for p in presences if not p.justifiee),
        },
    )


@eleve_requis
def eleve_cours(request):
    matieres = request.user.eleve.classe.matieres.all()
    cours = Cours.objects.filter(matiere__in=matieres).select_related("matiere")
    choisie = request.GET.get("matiere", "")
    if choisie.isdigit():
        cours = cours.filter(matiere_id=int(choisie))
    return render(request, "ecole/eleve/cours.html", {"cours": cours, "matieres": matieres, "choisie": choisie})
